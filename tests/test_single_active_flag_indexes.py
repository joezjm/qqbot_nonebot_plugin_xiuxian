"""条件唯一约束：数据库里只有普通标记列和普通唯一索引，由应用层写入标记。

原 SQLite 的 ``UNIQUE(col) WHERE 条件`` 曾被建成整列唯一，第二条已结算的拍卖会报
1062。现在标记列（进行中为 1，其余为 NULL）由应用的写入语句负责，唯一索引建在它上面；
91-core-runtime.sql 负责给已有库补列、回填和重建索引。
"""
from __future__ import annotations

import itertools
import unittest
import uuid

from nonebot_plugin_xiuxian_2.features.auction.session_start_repository import AuctionSessionStartSqlRepository
from nonebot_plugin_xiuxian_2.features.auction.settlement_repository import AuctionSettlementSqlRepository
from nonebot_plugin_xiuxian_2.features.void_realm.repository import encode
from nonebot_plugin_xiuxian_2.features.void_realm.run import new_run
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def _void_state(terminal: bool) -> str:
    run, _ = new_run(f"run/{uuid.uuid4()}", "owner", "seed")
    if terminal:
        run.phase = "terminal"
    return encode(run.to_dict())


_SEQUENCE = itertools.count(1)

NUMERIC = ("bigint", "int", "decimal", "double", "float", "tinyint", "smallint")

# (库, 表, 主键, 标记列, 唯一索引名, 索引其余列, 回填条件, 一条“进行中”的行, 一条“已结束”的行)
CASES = (
    ("game_db", "auction_sessions", "session_id", "active_flag", "auction_one_active_session", (),
     "status='active'", {"status": "active"}, {"status": "settled"}),
    ("game_db", "admin_qqid_batches", "batch_id", "active_flag", "admin_qqid_single_active", (),
     "status='active'", {"status": "active"}, {"status": "completed"}),
    ("game_db", "admin_stone_batch_operations", "operation_id", "active_flag",
     "admin_stone_batch_single_running_idx", ("operator_id", "requested_delta"), "status='running'",
     {"status": "running", "operator_id": "owner", "requested_delta": 1},
     {"status": "completed", "operator_id": "owner", "requested_delta": 1}),
    ("game_db", "void_realm_runs", "run_id", "active_flag", "void_realm_one_active_run", ("owner",),
     "json_extract(state_json,'$.phase')<>'terminal'",
     {"owner": "owner", "version": 1, "state_json": _void_state(False)},
     {"owner": "owner", "version": 1, "state_json": _void_state(True)}),
    ("player.db", "partner_cultivation_invites", "invite_id", "pending_flag", "partner_invite_pending_inviter",
     ("inviter_id",), "status='pending'",
     {"status": "pending", "inviter_id": "inviter", "target_id": "target"},
     {"status": "resolved", "inviter_id": "inviter", "target_id": "target"}),
)


def _rows(uow: DatabaseUnitOfWork, sql: str, params: tuple = ()) -> list[dict]:
    """按列名（小写）取行：MySQL 9 的 information_schema 列名是大写。"""
    cursor = uow.execute(sql, params)
    names = [column[0].lower() for column in cursor.description]
    rows = []
    for row in cursor.fetchall():
        # utf8mb4_bin 的列可能按 bytes 返回。
        rows.append(dict(zip(names, [value.decode("utf-8") if isinstance(value, bytes) else value for value in row])))
    return rows


def _insert(uow: DatabaseUnitOfWork, table: str, primary_key: str, values: dict) -> None:
    """补齐没有默认值的必填列后插入一行（标记列由调用方给出）。"""
    required = _rows(
        uow,
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = ? AND is_nullable = 'NO' "
        "AND column_default IS NULL AND extra NOT LIKE '%GENERATED%'",
        (table,),
    )
    values = dict(values)
    for column in required:
        if column["column_name"] in values:
            continue
        kind = column["data_type"]
        if kind in NUMERIC:
            # rowid 等整数列有唯一索引，每行取不同的值。
            values[column["column_name"]] = next(_SEQUENCE)
        elif "json" in kind:
            values[column["column_name"]] = "{}"
        elif "date" in kind or "time" in kind:
            values[column["column_name"]] = "2026-12-14 00:00:00"
        else:
            values[column["column_name"]] = str(uuid.uuid4())
    values[primary_key] = str(uuid.uuid4())
    columns = ", ".join(f"`{name}`" for name in values)
    marks = ", ".join("?" for _ in values)
    uow.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values()))


class SingleActiveFlagIndexTests(unittest.TestCase):
    def test_indexes_are_plain_unique_indexes_on_application_maintained_columns(self) -> None:
        # 同一张表上的第二个索引：同一目标只能有一条待处理邀请。
        same_table = (("player.db", "partner_cultivation_invites", "pending_flag",
                       "partner_invite_pending_target", ("target_id",)),)
        for database, table, _, flag, index, leading, _, _, _ in CASES:
            with self.subTest(index=index), DatabaseUnitOfWork(database, read_only=True) as uow:
                columns = _rows(uow, f"SHOW COLUMNS FROM {table} WHERE Field = ?", (flag,))
                self.assertEqual(len(columns), 1, f"{table}.{flag} 缺失：请执行 91-core-runtime.sql")
                self.assertNotIn("GENERATED", str(columns[0]["extra"]).upper())

                parts = _rows(uow, f"SHOW INDEX FROM {table} WHERE Key_name = ?", (index,))
                parts.sort(key=lambda part: int(part["seq_in_index"]))
                self.assertEqual([part["column_name"] for part in parts], [*leading, flag])
                self.assertTrue(all(part["expression"] is None for part in parts), "索引不能带表达式")

        for database, table, flag, index, leading in same_table:
            with self.subTest(index=index), DatabaseUnitOfWork(database, read_only=True) as uow:
                parts = _rows(uow, f"SHOW INDEX FROM {table} WHERE Key_name = ?", (index,))
                parts.sort(key=lambda part: int(part["seq_in_index"]))
                self.assertEqual([part["column_name"] for part in parts], [*leading, flag])

    def test_finished_rows_repeat_while_only_one_active_row_is_allowed(self) -> None:
        for database, table, primary_key, flag, _, _, active_condition, active, finished in CASES:
            with self.subTest(table=table, step="two finished rows"), DatabaseUnitOfWork(database) as uow:
                uow.execute(f"DELETE FROM {table}")
                for _ in range(2):
                    _insert(uow, table, primary_key, {**finished, flag: None})
                uow.commit()

            with self.subTest(table=table, step="first active"), DatabaseUnitOfWork(database) as uow:
                _insert(uow, table, primary_key, {**active, flag: 1})
                uow.commit()

            with self.subTest(table=table, step="second active"):
                with self.assertRaises(Exception) as caught, DatabaseUnitOfWork(database) as uow:
                    _insert(uow, table, primary_key, {**active, flag: 1})
                    uow.commit()
                self.assertIn("1062", str(caught.exception))

            with self.subTest(table=table, step="flags agree with rows"):
                with DatabaseUnitOfWork(database, read_only=True) as uow:
                    # 91-core-runtime.sql 的回填只看业务列：进行中的行标记为 1，其余为 NULL。
                    missing = _rows(
                        uow, f"SELECT COUNT(*) AS n FROM {table} WHERE {flag} IS NULL AND {active_condition}"
                    )[0]
                self.assertEqual(int(missing["n"]), 0)


class AuctionSessionFlagWriteTests(unittest.TestCase):
    """应用层两条写入语句负责标记：开始一场写 1，结算后清空，第二场才能结算。"""

    def test_sessions_start_and_settle_in_turn_through_the_repositories(self) -> None:
        database = "xiuxian.db"
        with DatabaseUnitOfWork(database) as uow:
            uow.execute("DELETE FROM auction_sessions")
            uow.commit()
        starter = AuctionSessionStartSqlRepository(database, "trade.db")
        settler = AuctionSettlementSqlRepository(database)

        for turn in (1, 2):
            started = starter.start(f"start-{turn}", f"session-{turn}", start_time=float(turn), end_time=float(turn) + 10, system_items=[{"item_id": 1, "name": "测试法器", "start_price": 10}])
            self.assertTrue(started.succeeded, started)

            settled = settler.settle_active(f"settle-{turn}", end_time=float(turn) + 20, fee_rate=0.1, item_types={})
            self.assertTrue(settled.succeeded, settled)

            with DatabaseUnitOfWork(database, read_only=True) as uow:
                rows = _rows(uow, "SELECT status, active_flag FROM auction_sessions ORDER BY start_time")
            # 第二场结算后有两行已结算：原 1062 场景，标记列已清空。
            self.assertEqual(rows, [{"status": "settled", "active_flag": None}] * turn)

        # 仍有会话进行中时，不能再开一场（约束和应用层检查都保留）。
        started = starter.start("start-3", "session-3", start_time=3.0, end_time=13.0, system_items=[{"item_id": 1, "name": "测试法器", "start_price": 10}])
        self.assertTrue(started.succeeded, started)
        with self.assertRaises(Exception) as caught, DatabaseUnitOfWork(database) as uow:
            _insert(uow, "auction_sessions", "session_id", {"status": "active", "active_flag": 1})
            uow.commit()
        self.assertIn("1062", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
