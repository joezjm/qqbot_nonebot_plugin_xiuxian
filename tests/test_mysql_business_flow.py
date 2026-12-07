"""End-to-end business flows (sign-in, makeup) on MySQL, against the generated DDL.

The application code runs unchanged: ``SignInApplication`` -> repository ->
``OperationLedger`` / ``OutboxStore`` -> ``DatabaseUnitOfWork`` (MySQL).  The
tables are the ones created by ``docs-bk/database-info/mysql-db/10-game_data.sql``
in the real ``game_data`` schema, not test-local copies, so a column type or a
default in the generated DDL that the code cannot live with shows up here.

Opt-in, because it writes into ``game_data``.  Point it only at a throwaway
instance whose schemas were created from the generated SQL
(``scripts/sqlite_to_mysql/import_verify.py`` does that):

    XIUXIAN_TEST_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    XIUXIAN_TEST_MYSQL_GAME_DATA=1 python -m pytest tests/test_mysql_business_flow.py

Every row the tests write carries the ``e2e-`` prefix and is removed again; no
other row of the schema is read or changed.
"""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from tests.test_mysql_uow import HOST, SOCKET, SUPPORTED, USER

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    OperationLedger,
    OutboxStore,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import close_pool

OPTED_IN = SUPPORTED and os.environ.get("XIUXIAN_TEST_MYSQL_GAME_DATA") == "1"
PREFIX = "e2e-"
GAME_TABLES = (
    "user_xiuxian",
    "sign_in_operations",
    "sign_in_daily",
    "operation_ledger",
    "operation_audit",
    "domain_outbox",
    "blessed_spot_operations",
    "natal_training_operations",
    "xianshi_watchlist",
    "xianshi_watch_operations",
    "boss_purchase_operations",
    "back",
    "void_realm_catalog",
    "user_cd",
    "closing_enter_operations",
    "closing_settlement_operations",
    "normal_training_operations",
    "work_daily_refresh_reset_targets",
    "lunhui_recall_operations",
    "lunhui_settlement_operations",
    "cultivation_reset_operations",
    "buffinfo",
)
# column carrying the e2e prefix in each table
KEY_COLUMN = {
    "user_xiuxian": "user_id",
    "sign_in_operations": "operation_id",
    "sign_in_daily": "operation_id",
    "operation_ledger": "operation_id",
    "operation_audit": "operation_id",
    "domain_outbox": "event_id",
    "blessed_spot_operations": "operation_id",
    "natal_training_operations": "operation_id",
    "xianshi_watchlist": "user_id",
    "xianshi_watch_operations": "operation_id",
    "boss_purchase_operations": "operation_id",
    "back": "user_id",
    "void_realm_catalog": "owner",
    "user_cd": "user_id",
    "closing_enter_operations": "operation_id",
    "closing_settlement_operations": "operation_id",
    "normal_training_operations": "operation_id",
    "work_daily_refresh_reset_targets": "user_id",
    "lunhui_recall_operations": "operation_id",
    "lunhui_settlement_operations": "operation_id",
    "cultivation_reset_operations": "operation_id",
    "buffinfo": "user_id",
}


class _Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class _Random:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, lower: int, upper: int) -> int:
        return max(lower, min(upper, self.value))


class _Effects:
    """A non-null effects object so that the outbox path is exercised."""

    def __init__(self) -> None:
        self.signed: list[tuple[str, bool]] = []

    def on_signed(self, *, user_id: str, operation_id: str, stone: int, replayed: bool):
        self.signed.append((operation_id, replayed))
        return None

    def on_makeup(self, **kwargs):
        return None


def _admin_connection():
    import mysql.connector

    options = {"unix_socket": SOCKET} if SOCKET else {"host": HOST}
    return mysql.connector.connect(user=USER, database="game_data", **options)


def _clean() -> None:
    cnx = _admin_connection()
    try:
        cur = cnx.cursor()
        for table in GAME_TABLES:
            cur.execute(f"DELETE FROM `{table}` WHERE `{KEY_COLUMN[table]}` LIKE %s", (f"{PREFIX}%",))
        cur.execute("DELETE FROM `domain_outbox` WHERE `event_id` LIKE %s", (f"buff.closing.effects:{PREFIX}%",))
        for table in ("mix_elixir_info", "natal_treasure", "boss", "boss_limit", "boss_weekly_purchases", "statistics", "xiuxian_tasks", "arena", "map_status", "map_explore_status", "reincarnation_memory", "world_boss_daily_limit_reset_targets"):
            cur.execute(f"DELETE FROM `player_data`.`{table}` WHERE `user_id` LIKE %s", (f"{PREFIX}%",))
        cur.execute("DELETE FROM `impart_data`.`xiuxian_impart` WHERE `user_id` LIKE %s", (f"{PREFIX}%",))
        cnx.commit()
    finally:
        cnx.close()


@unittest.skipUnless(OPTED_IN, "needs XIUXIAN_TEST_MYSQL_SOCKET and XIUXIAN_TEST_MYSQL_GAME_DATA=1")
class SignInOnMySQLTests(unittest.TestCase):
    TODAY = datetime(2026, 11, 12, 9, 0)

    def setUp(self) -> None:
        env = {
            "XIUXIAN_DB_BACKEND": "mysql",
            "XIUXIAN_MYSQL_USER": USER,
            "XIUXIAN_MYSQL_POOL_SIZE": "4",
        }
        if SOCKET:
            env["XIUXIAN_MYSQL_SOCKET"] = SOCKET
        else:
            env["XIUXIAN_MYSQL_HOST"] = HOST
        self._saved = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        close_pool()
        db_backend.set_dialect("mysql")

        self.directory = tempfile.TemporaryDirectory()
        # ``xiuxian.db`` is the game database: it maps to the ``game_data`` schema.
        self.database = Path(self.directory.name) / "xiuxian.db"
        _clean()
        self.addCleanup(self._teardown)

        self.effects = _Effects()
        self.application = SignInApplication(
            self.database,
            clock=_Clock(self.TODAY),
            random_source=_Random(300_000),
            makeup_cost=100_000,
            effects=self.effects,
        )
        self._add_user(f"{PREFIX}u1", 1_000_000)

    def _teardown(self) -> None:
        try:
            _clean()
        finally:
            close_pool()
            for key, value in self._saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            db_backend.set_dialect("sqlite")
            self.directory.cleanup()

    # -- helpers -----------------------------------------------------------

    def _add_user(self, user_id: str, stone: int, is_sign: int = 0) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO user_xiuxian(user_id, user_name, is_sign, stone) VALUES (?,?,?,?)",
                (user_id, "道友", is_sign, stone),
            )

    def _user(self, user_id: str) -> dict:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = uow.query_one(
                "SELECT is_sign, stone FROM user_xiuxian WHERE user_id = ?", (user_id,)
            )
        return {"is_sign": int(row["is_sign"]), "stone": as_int_like(row["stone"])}

    def _count(self, table: str, column: str, value: str) -> int:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return int(
                uow.query_one(f"SELECT COUNT(*) AS n FROM {table} WHERE {column} = ?", (value,))["n"]
            )

    def _ledger(self, operation_id: str, action: str) -> dict | None:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = OperationLedger().get(uow, operation_id, action)
        return None if row is None else {"status": row.status, "has_result": bool(row.result_json)}

    # -- legacy connection + read-only entry points -----------------------

    def test_legacy_connections_and_read_only_query_use_mysql_only(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.readonly import ReadOnlyQuery

        self.assertFalse(self.database.exists())
        self.assertTrue(db_backend.database_exists(self.database))
        with db_backend.connect(self.database) as connection:
            self.assertTrue(connection.table_exists("user_xiuxian"))
            self.assertIn("stone", connection.column_names("user_xiuxian"))
            result = connection.execute("SELECT stone FROM user_xiuxian WHERE user_id=?", (f"{PREFIX}u1",))
            self.assertEqual(as_int_like(result.fetchone()["stone"]), 1_000_000)
            self.assertEqual(result.description[0][0], "stone")
            self.assertEqual(result.rowcount, -1)
        reader = ReadOnlyQuery(self.database)
        self.assertEqual(as_int_like(reader.one("SELECT stone FROM user_xiuxian WHERE user_id=?",
                                                  (f"{PREFIX}u1",))["stone"]), 1_000_000)
        self.assertFalse(self.database.exists(), "MySQL connection must not open a SQLite game database")
        with self.assertRaises(RuntimeError):
            with db_backend.connect_readonly(self.database) as connection:
                with self.assertRaises(Exception):
                    connection.execute("UPDATE user_xiuxian SET stone=0 WHERE user_id=?", (f"{PREFIX}u1",))
        self.assertEqual(self._user(f"{PREFIX}u1")["stone"], 1_000_000)

    def test_historical_message_file_is_not_silently_migrated_into_sqlite(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.message_archive import (
            MessageDatabaseMigrationConflict, migrate_legacy_message_db,
        )

        source = Path(self.directory.name) / "old-message.db"
        target = Path(self.directory.name) / "message.db"
        source.write_bytes(b"historical message database")
        with self.assertRaises(MessageDatabaseMigrationConflict):
            migrate_legacy_message_db(source, target)
        self.assertEqual(source.read_bytes(), b"historical message database")
        self.assertFalse(target.exists())

    def test_legacy_connection_transaction_rolls_back_on_error(self) -> None:
        user = f"{PREFIX}u1"
        conn = db_backend.connect(self.database)
        try:
            conn.execute("UPDATE user_xiuxian SET stone = stone - ? WHERE user_id=?", (300_000, user))
            self.assertEqual(as_int_like(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=?",
                                                       (user,)).fetchone()[0]), 700_000)
            conn.rollback()
            self.assertEqual(self._user(user)["stone"], 1_000_000)
            conn.execute("UPDATE user_xiuxian SET stone = stone - ? WHERE user_id=?", (200_000, user))
            conn.commit()
            self.assertEqual(self._user(user)["stone"], 800_000)
        finally:
            conn.close()
        self.assertFalse(self.database.exists())

    def test_reset_retention_only_prunes_old_completed_detail(self) -> None:
        from nonebot_plugin_xiuxian_2.features.maintenance.reset_target_retention import prune_reset_targets

        old, running, missing, malformed, recent = (
            "2040-01-01", "2040-01-02", "2040-01-03", "2040-0x-04", "2042-11-01"
        )
        dates = (old, running, malformed, recent)
        user = f"{PREFIX}retention"
        player_db = Path(self.directory.name) / "player.db"

        def clean_parent_operations():
            with _admin_connection() as cnx:
                cur = cnx.cursor()
                for schema, table in (
                    ("game_data", "work_daily_refresh_reset_operations"),
                    ("player_data", "world_boss_daily_limit_reset_operations"),
                ):
                    cur.execute(f"DELETE FROM `{schema}`.`{table}` WHERE business_date IN (%s,%s,%s,%s)", dates)
                cnx.commit()

        self.addCleanup(clean_parent_operations)
        for database, target, parent, is_work in (
            (self.database, "work_daily_refresh_reset_targets", "work_daily_refresh_reset_operations", True),
            (player_db, "world_boss_daily_limit_reset_targets",
             "world_boss_daily_limit_reset_operations", False),
        ):
            with DatabaseUnitOfWork(database) as uow:
                for day, status in ((old, "completed"), (running, "running"),
                                    (malformed, "completed"), (recent, "completed")):
                    if is_work:
                        uow.execute(f"INSERT INTO {parent}(business_date,reset_count,total,status,created_at,updated_at) "
                                    "VALUES(?,?,?,?,?,?)", (day, 3, 3, status, "2026-01-01", "2026-01-01"))
                    else:
                        uow.execute(f"INSERT INTO {parent}(business_date,total,status,created_at,updated_at) "
                                    "VALUES(?,?,?,?,?)", (day, 3, status, "2026-01-01", "2026-01-01"))
                for day, suffix, status in (
                    (old, "old-1", "applied"), (old, "old-2", "skipped"),
                    (old, "pending", "pending"), (running, "running", "applied"),
                    (missing, "missing", "applied"), (malformed, "malformed", "applied"),
                    (recent, "recent", "applied"),
                ):
                    uow.execute(f"INSERT INTO {target}(business_date,user_id,status,updated_at) "
                                "VALUES(?,?,?,?)", (day, f"{user}-{suffix}", status, "2026-01-01"))
        kwargs = dict(state_path=Path(self.directory.name) / "retention.json", today="2042-11-09",
                      retention_days=30, batch_size=1)
        self.assertTrue(db_backend.database_exists(self.database))
        self.assertTrue(db_backend.database_exists(player_db))
        from nonebot_plugin_xiuxian_2.features.maintenance.reset_target_retention import TASKS, _tables_ready
        for database, task in ((self.database, TASKS[0]), (player_db, TASKS[1])):
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                self.assertTrue(_tables_ready(uow, task), (database, task))
        report = prune_reset_targets(self.database, player_db, **kwargs)
        self.assertEqual(report.deleted, 4, report)
        for database, target, parent in (
            (self.database, "work_daily_refresh_reset_targets", "work_daily_refresh_reset_operations"),
            (player_db, "world_boss_daily_limit_reset_targets", "world_boss_daily_limit_reset_operations"),
        ):
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                rows = uow.query_all(f"SELECT business_date,status FROM {target} WHERE user_id LIKE ?",
                                     (f"{user}%",))
                self.assertEqual(sorted((r["business_date"], r["status"]) for r in rows),
                                 sorted(((old, "pending"), (running, "applied"), (missing, "applied"),
                                         (malformed, "applied"), (recent, "applied"))))
                self.assertEqual(uow.query_one(f"SELECT status FROM {parent} WHERE business_date=?",
                                               (old,))["status"], "completed")
        self.assertEqual(prune_reset_targets(self.database, player_db, **kwargs).deleted, 0)
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())

    def test_closing_enter_and_settle_commit_once_without_sqlite_files(self) -> None:
        from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
        from nonebot_plugin_xiuxian_2.features.buff.closing_enter_repository import ClosingEnterSqlRepository

        user, player_db = f"{PREFIX}u1", Path(self.directory.name) / "player.db"
        started_at = "2026-11-12 09:00:00.000000"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("INSERT INTO user_cd(user_id,type,create_time) VALUES(?,?,?)", (user, 0, "0"))
        app = BuffApplication(self.database, player_db, clock=_Clock(self.TODAY))
        first = app.closing_enter(operation_id=f"{PREFIX}enter", user_id=user, started_at=started_at)
        replay = app.closing_enter(operation_id=f"{PREFIX}enter", user_id=user, started_at="later")
        self.assertTrue(first.ok, first)
        self.assertTrue(replay.replayed)
        self.assertEqual(first.data, replay.data)
        self.assertEqual(first.data["entry_count"], 1)
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            self.assertEqual(int(uow.query_one('SELECT "闭关次数" FROM statistics WHERE user_id=?',
                                               (user,))["闭关次数"]), 1)
        self.assertEqual(ClosingEnterSqlRepository(self.database, player_db).enter(
            f"{PREFIX}enter", user, "even-later").status, "duplicate")
        args = dict(operation_id=f"{PREFIX}settle", user_id=user, expected_create_time=started_at,
                    exp_gain=20, stone_cost=100, new_hp=30, new_mp=40, new_atk=5,
                    new_power=6, exp_time=45)
        applied = app.closing_settle(**args)
        self.assertTrue(applied.ok, applied)
        self.assertTrue(app.closing_settle(**args).replayed)
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            player = uow.query_one("SELECT exp,stone FROM user_xiuxian WHERE user_id=?", (user,))
            cd = uow.query_one("SELECT type FROM user_cd WHERE user_id=?", (user,))
            self.assertEqual((as_int_like(player["exp"]), as_int_like(player["stone"])), (20, 999_900))
            self.assertEqual(int(cd["type"]), 0)
        self.assertEqual(self._count("closing_enter_operations", "operation_id", f"{PREFIX}enter"), 1)
        self.assertEqual(self._count("closing_settlement_operations", "operation_id", f"{PREFIX}settle"), 1)
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())

    def test_mining_start_and_complete_once_without_sqlite_files(self) -> None:
        from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
        from nonebot_plugin_xiuxian_2.features.buff.training_start_repository import NormalTrainingStartSqlRepository
        from nonebot_plugin_xiuxian_2.features.buff.training_complete_repository import NormalTrainingCompleteSqlRepository

        user, player_db, operation = f"{PREFIX}u1", Path(self.directory.name) / "player.db", f"{PREFIX}mining"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE user_xiuxian SET exp=100 WHERE user_id=?", (user,))
            uow.execute("INSERT INTO user_cd(user_id,type,create_time) VALUES(?,?,?)", (user, 0, "0"))
        app = BuffApplication(self.database, player_db, clock=_Clock(self.TODAY))
        start = dict(operation_id=operation, user_id=user, kind="mining", expected_exp=100,
                     expected_stone=1_000_000, reward=200, exp_cap=500,
                     power_multiplier=1.0, duration_seconds=0, now=self.TODAY)
        first = app.training_start(**start)
        self.assertTrue(first.ok, first)
        self.assertTrue(app.training_start(**start).replayed)
        self.assertEqual(NormalTrainingStartSqlRepository(self.database).start(**{
            "operation_id": operation, "user_id": user, "kind": "mining",
            "expected_exp": 100, "expected_stone": 1_000_000, "reward": 200,
            "exp_cap": 500, "power_multiplier": 1.0, "duration_seconds": 0,
            "now": self.TODAY,
        }).status, "duplicate")
        finish = dict(operation_id=operation, user_id=user, task_period="2026-W46")
        completed = app.training_complete(**finish)
        self.assertTrue(completed.ok, completed)
        self.assertTrue(app.training_complete(**finish).replayed)
        self.assertEqual(NormalTrainingCompleteSqlRepository(self.database, player_db).complete(
            operation, "2026-W46", user).status, "duplicate")
        self.assertEqual(self._user(user)["stone"], 1_000_200)
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT type FROM user_cd WHERE user_id=?", (user,))["type"]), 0)
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            stat = uow.query_one('SELECT "凡人挖矿次数","灵石获取" FROM statistics WHERE user_id=?', (user,))
            self.assertEqual((int(stat["凡人挖矿次数"]), int(stat["灵石获取"])), (1, 200))
        self.assertEqual(self._count("normal_training_operations", "operation_id", operation), 1)
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())

    def test_blessed_spot_first_open_and_replay_on_preinstalled_fields(self) -> None:
        from nonebot_plugin_xiuxian_2.features.buff.transaction_service import BlessedSpotService

        user, op = f"{PREFIX}u1", f"{PREFIX}field-open"
        service = BlessedSpotService(self.database, Path(self.directory.name) / "player.db")
        first = service.open(op, user, 100_000, "灵田", "2026-11-12 09:00:00")
        self.assertEqual(first.status, "applied")
        self.assertEqual(service.open(op, user, 100_000, "灵田", "2026-11-12 09:00:00").status, "duplicate")
        self.assertEqual(self._user(user)["stone"], 900_000)
        with DatabaseUnitOfWork(Path(self.directory.name) / "player.db", read_only=True) as uow:
            row = uow.query_one('SELECT "灵田数量", "收取时间" FROM mix_elixir_info WHERE user_id=?', (user,))
            self.assertEqual(str(row["灵田数量"]), "1")
            self.assertEqual(str(row["收取时间"]), "2026-11-12 09:00:00")
        self.assertEqual(self._count("blessed_spot_operations", "operation_id", op), 1)
        self.assertFalse((Path(self.directory.name) / "player.db").exists())

    def test_map_candidate_nearby_profile_and_escaped_name_search(self) -> None:
        from nonebot_plugin_xiuxian_2.features.dongfu.nearby_target_repository import DongfuNearbyTargetSqlQueryRepository
        from nonebot_plugin_xiuxian_2.features.info.profile_repository import PlayerProfileSqlRepository
        from nonebot_plugin_xiuxian_2.features.map.random_target_repository import MapRandomTargetSqlQueryRepository

        player_db = Path(self.directory.name) / "player.db"
        source, target = f"{PREFIX}u1", f"{PREFIX}neighbor"
        name = "隔壁_%道友"
        self._add_user(target, 0)
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE user_xiuxian SET user_name=?, power=? WHERE user_id=?",
                        (name, 100, target))
        with DatabaseUnitOfWork(player_db) as uow:
            uow.executemany("INSERT INTO map_status(user_id,realm,heaven,node_id) VALUES(?,?,?,?)",
                            [(user, "凡界", "一重天", "node-1") for user in (source, target)])
        candidates = MapRandomTargetSqlQueryRepository(player_db, self.database)
        upper = candidates.upper_rowids()
        self.assertIsNotNone(upper)
        position = ("凡界", "一重天", "node-1")
        rows = candidates.page(None, upper, position, source)
        self.assertEqual(len(rows), 1)
        self.assertEqual(candidates.candidate((rows[0]["map_cursor"], rows[0]["profile_cursor"]),
                                             upper, position, source)["user_id"], target)
        nearby = DongfuNearbyTargetSqlQueryRepository(self.database, player_db)
        self.assertEqual(nearby.get(source, name)["user_id"], target)
        self.assertEqual(PlayerProfileSqlRepository(self.database).search_users(name),
                         [{"id": target, "name": name}])
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())

    def test_cultivation_reset_updates_player_and_stat_once(self) -> None:
        from nonebot_plugin_xiuxian_2.features.lunhui.transaction_service import CultivationResetService

        user, operation = f"{PREFIX}u1", f"{PREFIX}cultivation-reset"
        player_db = Path(self.directory.name) / "player.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE user_xiuxian SET level=?,exp=? WHERE user_id=?",
                        ("感气境中期", 900, user))
        service = CultivationResetService(self.database, player_database=player_db)
        self.assertEqual(service.reset(operation, user, "感气境中期", 900).status, "applied")
        self.assertEqual(service.reset(operation, user, "感气境中期", 900).status, "duplicate")
        self.assertEqual(service.reset(f"{PREFIX}stale-reset", user, "感气境中期", 900).status,
                         "state_changed")
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = uow.query_one("SELECT level,exp FROM user_xiuxian WHERE user_id=?", (user,))
            self.assertEqual((row["level"], as_int_like(row["exp"])), ("江湖好手", 100))
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            self.assertEqual(int(uow.query_one('SELECT "自废修为次数" FROM statistics WHERE user_id=?',
                                               (user,))["自废修为次数"]), 1)
        self.assertEqual(self._count("cultivation_reset_operations", "operation_id", operation), 1)
        self.assertFalse(player_db.exists())

    def test_reincarnation_recall_is_atomic_and_replayed(self) -> None:
        from nonebot_plugin_xiuxian_2.features.lunhui.repository import LunhuiRepository
        from nonebot_plugin_xiuxian_2.features.lunhui.transaction_service import LunhuiRecallService

        user, operation = f"{PREFIX}u1", f"{PREFIX}recall-1"
        player_db = Path(self.directory.name) / "player.db"
        with DatabaseUnitOfWork(player_db) as uow:
            uow.execute("INSERT INTO reincarnation_memory(user_id,main_buff,retrieved_main) VALUES(?,?,0)",
                        (user, 42))
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("INSERT INTO buffinfo(user_id,main_buff) VALUES(?,0)", (user,))
        service = LunhuiRecallService(self.database, player_db)
        self.assertEqual(service.recall(f"{PREFIX}stale", user, "main_buff", 43).status,
                         "state_changed")
        self.assertEqual(service.recall(operation, user, "main_buff", 42).status, "applied")
        self.assertEqual(service.recall(operation, user, "main_buff", 99).status, "duplicate")
        self.assertEqual(service.get_result(operation).skill_id, 42)
        self.assertTrue(LunhuiRepository(self.database, player_db).get_reincarnation_memory(user)[
            "retrieved"]["main"])
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT main_buff FROM buffinfo WHERE user_id=?", (user,))[
                "main_buff"]), 42)
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            stats = uow.query_one('SELECT "回忆前世次数","回忆前世主功法" FROM statistics WHERE user_id=?',
                                  (user,))
            self.assertEqual((int(stats["回忆前世次数"]), int(stats["回忆前世主功法"])), (1, 1))
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())

    def test_reincarnation_settlement_across_three_schemas_is_atomic(self) -> None:
        from nonebot_plugin_xiuxian_2.features.lunhui.repository import LunhuiRepository
        from nonebot_plugin_xiuxian_2.features.lunhui.transaction_service import LunhuiSettlementService

        user, operation = f"{PREFIX}u1", f"{PREFIX}lunhui-1"
        player_db = Path(self.directory.name) / "player.db"
        impart_db = Path(self.directory.name) / "xiuxian_impart.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE user_xiuxian SET level=?,exp=?,root=?,root_type=?,root_level=? "
                        "WHERE user_id=?", ("元婴境", 1000, "旧灵根", "火", 4, user))
            uow.execute("INSERT INTO buffinfo(user_id,main_buff,effect1_buff,effect2_buff) "
                        "VALUES(?,?,?,?)", (user, 42, 9, 8))
        with DatabaseUnitOfWork(impart_db) as uow:
            uow.execute("INSERT INTO xiuxian_impart(user_id,stone_num,stone_num_exact,"
                        "stone_num_precision_state,exp_day) VALUES(?,?,?,?,?)",
                        (user, 1000, "1000", "exact", 50))
        service = LunhuiSettlementService(self.database, player_db, impart_db)
        request = dict(operation_id=operation, user_id=user, expected_level="元婴境",
                       root_key=0, expected_root_type="火", expected_exp=1000,
                       expected_stone=1_000_000, expected_root_level=4,
                       expected_buffs={"main_buff": 42, "effect1_buff": 9, "effect2_buff": 8},
                       expected_impart_exp_day=50, expected_impart_stone=1000)
        applied = service.settle(**request)
        self.assertEqual(applied.status, "applied", applied)
        self.assertEqual((applied.stone, applied.root_level, applied.wishing_stones),
                         (1_000_000, 5, 10))
        self.assertEqual(service.settle(**request).status, "duplicate")
        self.assertEqual(service.settle(**{**request, "operation_id": f"{PREFIX}stale"}).status,
                         "state_changed")
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            record = uow.query_one("SELECT level,root_level,exp,stone FROM user_xiuxian "
                                   "WHERE user_id=?", (user,))
            self.assertEqual((record["level"], int(record["root_level"]),
                              as_int_like(record["exp"]), as_int_like(record["stone"])),
                             ("江湖好手", 5, 100, 1_000_000))
            self.assertEqual(int(uow.query_one("SELECT goods_num FROM back WHERE user_id=? "
                                               "AND goods_id=?", (user, 20005))["goods_num"]), 10)
        with DatabaseUnitOfWork(impart_db, read_only=True) as uow:
            row = uow.query_one("SELECT stone_num,stone_num_exact,exp_day "
                                "FROM xiuxian_impart WHERE user_id=?", (user,))
            self.assertEqual((as_int_like(row["stone_num"]), as_int_like(row["stone_num_exact"]),
                              as_int_like(row["exp_day"])), (0, 0, 0))
        memory = LunhuiRepository(self.database, player_db).get_reincarnation_memory(user)
        self.assertEqual((memory["main_buff"], memory["effect1_buff"], memory["effect2_buff"]),
                         (42, 9, 8))
        self.assertFalse(memory["retrieved"]["effect1"])
        self.assertFalse(memory["retrieved"]["effect2"])
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            stats = uow.query_one('SELECT "轮回次数","无限轮回次数" FROM statistics WHERE user_id=?',
                                  (user,))
            self.assertEqual((int(stats["轮回次数"]), int(stats["无限轮回次数"])), (1, 1))
        self.assertEqual(self._count("lunhui_settlement_operations", "operation_id", operation), 1)
        self.assertFalse(self.database.exists())
        self.assertFalse(player_db.exists())
        self.assertFalse(impart_db.exists())

    def test_reincarnation_memory_read_without_sqlite_file(self) -> None:
        from nonebot_plugin_xiuxian_2.features.lunhui.repository import LunhuiRepository

        player_db = Path(self.directory.name) / "player.db"
        user = f"{PREFIX}u1"
        repository = LunhuiRepository(self.database, player_db)
        self.assertIsNone(repository.get_reincarnation_memory(user))
        with DatabaseUnitOfWork(player_db) as uow:
            uow.execute(
                "INSERT INTO reincarnation_memory(user_id,main_buff,sub_buff,retrieved_main,memory_level) "
                "VALUES(?,?,?,?,?)",
                (user, 42, 7, 0, "筑基"),
            )
        memory = repository.get_reincarnation_memory(user)
        self.assertEqual(memory["main_buff"], 42)
        self.assertEqual(memory["sub_buff"], 7)
        self.assertEqual(memory["memory_level"], "筑基")
        self.assertFalse(memory["retrieved"]["main"])
        self.assertFalse(player_db.exists())

    def test_exploration_snapshot_beyond_small_varchar_round_trips(self) -> None:
        from nonebot_plugin_xiuxian_2.features.map.repository import (
            MapExploreStatusSqlQueryRepository, MapExploreStatusSqlWriteRepository,
        )

        user = f"{PREFIX}u1"
        player_db = Path(self.directory.name) / "player.db"
        snapshot = '{"rewards":[' + ','.join(f'"reward-{i}"' for i in range(60)) + ']}'
        self.assertGreater(len(snapshot), 255)
        state = {"running": 1, "node_type": "mine", "node_name": "矿洞",
                 "start_time": "2026-11-12 09:00:00", "duration_min": 10,
                 "settlement": snapshot, "max_duration_min": 30, "interval_min": 5}
        self.assertEqual(MapExploreStatusSqlWriteRepository(player_db).save(user, state)["settlement"], snapshot)
        self.assertEqual(MapExploreStatusSqlQueryRepository(player_db).get(user)["settlement"], snapshot)
        self.assertFalse(player_db.exists())

    def test_puppet_state_and_null_safe_daily_pill_reset(self) -> None:
        from nonebot_plugin_xiuxian_2.features.puppet.status_repository import PuppetStatusSqlRepository
        from nonebot_plugin_xiuxian_2.features.back.daily_pill_usage_reset_repository import DailyPillUsageResetSqlRepository

        user = f"{PREFIX}u1"
        puppet = PuppetStatusSqlRepository(self.database)
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE user_xiuxian SET puppet_status=NULL WHERE user_id=?", (user,))
        applied = puppet.set_enabled(f"{PREFIX}puppet-1", user, 1)
        self.assertEqual((applied.status, applied.affected_rows), ("applied", 1))
        self.assertEqual(puppet.set_enabled(f"{PREFIX}puppet-1", user, 1).status, "duplicate")
        self.assertEqual(puppet.get_status(user), 1)
        high = puppet.enabled_user_high_watermark()
        self.assertIn(user, [row.user_id for row in puppet.list_enabled_users(0, high)])
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            others = int(uow.query_one("SELECT COUNT(*) AS n FROM back WHERE user_id NOT LIKE ?",
                                       (f"{PREFIX}%",))["n"])
        if others:
            self.skipTest("daily pill reset updates all players: isolation requires no non-test inventory")
        with DatabaseUnitOfWork(self.database) as uow:
            for goods_id, day_num in ((991101, None), (991102, 3), (991103, 0)):
                uow.execute("INSERT INTO back(user_id,goods_id,goods_type,goods_num,day_num) VALUES(?,?,?,?,?)",
                            (user, goods_id, "丹药", 1, day_num))
        repo = DailyPillUsageResetSqlRepository(self.database)
        first = repo.reset(f"{PREFIX}pill-reset", "2026-11-12")
        self.assertEqual((first.status, first.affected_rows), ("applied", 2))
        self.assertEqual(repo.reset(f"{PREFIX}pill-reset", "2026-11-12").status, "duplicate")
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            self.assertEqual([row["day_num"] for row in uow.query_all(
                "SELECT day_num FROM back WHERE user_id=? ORDER BY goods_id", (user,))], [0, 0, 0])
        self.assertFalse(self.database.exists())

    def test_legacy_arena_rank_queries_use_mysql_reserved_column(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite

        self.assertEqual(rewrite("SELECT 'rank' AS value, RANK() OVER(ORDER BY score), rank FROM arena")[0],
                         "SELECT 'rank' AS value, RANK() OVER(ORDER BY score), `rank` FROM arena")
        player_db, user = Path(self.directory.name) / "player.db", f"{PREFIX}u1"
        with db_backend.connect(player_db) as conn:
            conn.execute("INSERT INTO arena(user_id,rank) VALUES(?,?)", (user, "青铜"))
            conn.commit()
            row = conn.execute("SELECT score,rank FROM arena WHERE user_id=?", (user,)).fetchone()
            self.assertEqual(row["rank"], "青铜")
            changed = conn.execute("UPDATE player_data.arena SET rank=? WHERE user_id=? AND rank=?",
                                   ("白银", user, "青铜"))
            self.assertEqual(changed.rowcount, 1)
            conn.commit()
            self.assertEqual(conn.execute("SELECT rank FROM arena WHERE user_id=?", (user,)).fetchone()[0], "白银")
        self.assertFalse(player_db.exists())

    def test_world_boss_weekly_and_daily_reads_do_not_require_a_db_file(self) -> None:
        from nonebot_plugin_xiuxian_2.features.boss.repository import BossPurchaseSqlRepository
        from nonebot_plugin_xiuxian_2.features.boss.battle_repository import WorldBossBattleSettlementSqlRepository

        user = f"{PREFIX}u1"
        player_db = Path(self.directory.name) / "player.db"
        with DatabaseUnitOfWork(player_db) as uow:
            uow.execute("INSERT INTO boss_weekly_purchases(user_id, weekly_purchases) VALUES(?,?)",
                        (user, '{"_last_reset":"2026-11-12","7":2}'))
            uow.execute("INSERT INTO boss(user_id,boss_battle_count,boss_integral,boss_stone) VALUES(?,?,?,?)",
                        (user, 3, 40, 50))
        self.assertFalse(player_db.exists())
        weekly = BossPurchaseSqlRepository(self.database, player_db).weekly_purchases(user, self.TODAY.date())
        self.assertEqual(weekly["7"], 2)
        snapshot = WorldBossBattleSettlementSqlRepository(self.database, player_db).daily_limit_snapshot(user)
        self.assertEqual((snapshot.battle_count, snapshot.integral, snapshot.stone), (3, 40, 50))
        self.assertFalse(player_db.exists())

    def test_boss_purchase_spends_integral_once_and_updates_weekly_snapshot(self) -> None:
        from nonebot_plugin_xiuxian_2.features.boss.transaction_service import BossPurchaseService
        from nonebot_plugin_xiuxian_2.features.boss.repository import BossPurchaseSqlRepository

        user, op = f"{PREFIX}u1", f"{PREFIX}boss-buy"
        player_db = Path(self.directory.name) / "player.db"
        with DatabaseUnitOfWork(player_db) as uow:
            uow.execute("INSERT INTO boss_limit(user_id,integral) VALUES(?,?)", (user, 500))
            uow.execute("INSERT INTO boss_weekly_purchases(user_id,weekly_purchases) VALUES(?,?)",
                        (user, '{"_last_reset":"2026-11-12"}'))
        args = (op, user, 7, "灵丹", "丹药", 2, 50, 5, 500, {"_last_reset": "2026-11-12"}, 99)
        service = BossPurchaseService(self.database, player_db)
        first = service.purchase(*args, today=self.TODAY.date())
        self.assertEqual(first.status, "applied", first)
        replay = service.purchase(*args, today=self.TODAY.date())
        self.assertEqual(replay.status, "duplicate", replay)
        self.assertEqual((first.integral, first.purchased, first.inventory), (400, 2, 2))
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT integral FROM boss_limit WHERE user_id=?", (user,))["integral"]), 400)
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT goods_num FROM back WHERE user_id=? AND goods_id=?", (user, 7))["goods_num"]), 2)
        self.assertEqual(BossPurchaseSqlRepository(self.database, player_db).weekly_purchases(user, self.TODAY.date())["7"], 2)
        self.assertEqual(self._count("boss_purchase_operations", "operation_id", op), 1)
        self.assertFalse(player_db.exists())

    def test_xianshi_case_insensitive_watch_replay_and_remove(self) -> None:
        from nonebot_plugin_xiuxian_2.features.trade.xianshi_watch_repository import XianshiWatchSqlRepository

        user = f"{PREFIX}u1"
        watch = XianshiWatchSqlRepository(self.database)
        first = watch.add(f"{PREFIX}watch-1", user, "PetPill")
        self.assertEqual(first.status, "added", first)
        self.assertEqual(watch.add(f"{PREFIX}watch-2", user, "petpill").status, "duplicate")
        self.assertEqual(watch.names(user), ["PetPill"])
        removed = watch.remove(f"{PREFIX}watch-3", user, "PETPILL")
        self.assertEqual(removed.status, "removed", removed)
        self.assertEqual(watch.names(user), [])
        self.assertEqual(self._count("xianshi_watch_operations", "operation_id", f"{PREFIX}watch-1"), 1)
        self.assertFalse(self.database.exists())

    def test_void_realm_catalog_unlock_and_upgrade_with_reserved_rank(self) -> None:
        from nonebot_plugin_xiuxian_2.features.void_realm.content import IDENTITIES
        from nonebot_plugin_xiuxian_2.features.void_realm.repository import VoidRealmRepository
        from nonebot_plugin_xiuxian_2.features.void_realm.run import Gain

        owner = f"{PREFIX}u1"
        key = next(iter(IDENTITIES))
        repo = VoidRealmRepository(self.database)
        with repo._uow(writable=True) as uow:
            repo.require_schema(uow)
            first = repo._gain(uow, owner, f"{PREFIX}run-1", f"{PREFIX}op-1", Gain("identity", key, 1))
            latest = repo._gain(uow, owner, f"{PREFIX}run-2", f"{PREFIX}op-2", Gain("identity", key, 2))
        self.assertEqual((int(first["rank"]), int(latest["rank"])), (1, 2))
        self.assertEqual(repo.catalog(owner)[0]["rank"], 2)
        self.assertFalse(self.database.exists())

    def test_message_archive_write_reply_retention_and_capacity(self) -> None:
        from unittest.mock import patch
        from nonebot_plugin_xiuxian_2.infrastructure.database import message_archive

        def clean_messages() -> None:
            with _admin_connection() as cnx:
                cur = cnx.cursor()
                cur.execute("DELETE FROM message_data.messages WHERE message_id LIKE %s", (f"{PREFIX}%",))
                cur.execute("DELETE FROM message_data.user_nicknames WHERE user_id LIKE %s", (f"{PREFIX}%",))
                cnx.commit()

        clean_messages()
        self.addCleanup(clean_messages)
        message_db = Path(self.directory.name) / "message.db"
        old = "2000-01-01 00:00:00"
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with db_backend.connect(message_db) as conn:
            cur = conn.cursor()
            for msg, scene, created in (
                (f"{PREFIX}received", "group", old),
                (f"{PREFIX}old", "group", old),
                (f"{PREFIX}recent", "private", now),
            ):
                message_archive._execute_insert_message_record(cur, {
                    "message_id": msg, "direction": "recv", "scene": scene,
                    "adapter": "test", "bot_id": "bot", "group_id": f"{PREFIX}group",
                    "user_id": f"{PREFIX}u1", "content": "synthetic", "created_at": created,
                })
            message_archive._execute_record_group_user_nickname(cur, {
                "scene": "group", "user_id": f"{PREFIX}u1", "username": "测试道友",
                "adapter": "test", "bot_id": "bot", "group_id": f"{PREFIX}group",
            })
            message_archive._execute_increase_recv_reply_used_count(cur, {
                "source_message_id": f"{PREFIX}received", "adapter": "test",
                "bot_id": "bot", "scene": "group", "group_id": f"{PREFIX}group",
                "user_id": f"{PREFIX}u1",
            })
            conn.commit()
            self.assertGreater(message_archive._message_db_size_mb(conn), 0)
            self.assertEqual(conn.execute(
                "SELECT reply_used_count FROM messages WHERE message_id=%s", (f"{PREFIX}received",)
            ).fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM user_nicknames WHERE user_id=%s", (f"{PREFIX}u1",)
            ).fetchone()[0], 1)
            # Force a threshold crossing without writing large message payloads.
            with patch.object(message_archive, "_message_db_size_mb", side_effect=(1.2, 0.5, 0.5)):
                self.assertEqual(message_archive._cleanup_message_db_by_size(conn, 1), 1)
            self.assertEqual(message_archive._cleanup_message_db_by_keep_days(conn, 1, 0), 1)
            self.assertEqual(conn.execute(
                "SELECT message_id FROM messages WHERE message_id LIKE %s", (f"{PREFIX}%",)
            ).fetchone()[0], f"{PREFIX}recent")
        self.assertFalse(message_db.exists())

    def test_message_capacity_multiple_batches_keeps_recent_messages(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database import message_archive

        message_db = Path(self.directory.name) / "message.db"
        with db_backend.connect(message_db) as conn:
            for index in range(42):
                conn.execute(
                    "INSERT INTO messages(adapter,direction,scene,message_id,content,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s)",
                    ("test", "recv", "group", f"{PREFIX}capacity-{index}",
                     "short" if index < 20 else "x" * 55_000, "2026-11-12 09:00:00"),
                )
            conn.commit()
            self.addCleanup(lambda: self._delete_capacity_messages())
            self.assertGreater(message_archive._message_db_size_mb(conn), 1.0)
            deleted = message_archive._cleanup_message_db_by_size(conn, 1)
            self.assertGreater(deleted, 1)
            self.assertLess(deleted, 42, "capacity cleanup must not delete all archived messages")
            self.assertLess(message_archive._message_db_size_mb(conn), 1.0)
            self.assertIsNotNone(conn.execute(
                "SELECT id FROM messages WHERE message_id=?", (f"{PREFIX}capacity-41",)
            ).fetchone())

    def _delete_capacity_messages(self) -> None:
        with _admin_connection() as cnx:
            cur = cnx.cursor()
            cur.execute("DELETE FROM message_data.messages WHERE message_id LIKE %s", (f"{PREFIX}capacity-%",))
            cnx.commit()

    def test_natal_training_first_access_on_preinstalled_fields(self) -> None:
        from nonebot_plugin_xiuxian_2.features.natal_treasure.training_repository import NatalTrainingSqlRepository

        player_db = Path(self.directory.name) / "player.db"
        user, op = f"{PREFIX}u1", f"{PREFIX}natal-train"
        with DatabaseUnitOfWork(player_db) as uow:
            uow.execute("INSERT INTO natal_treasure(user_id,form,level,exp,max_exp) VALUES(?,?,?,?,?)",
                        (user, 1, 0, 0, 100))
        repository = NatalTrainingSqlRepository(self.database, player_db)
        args = dict(base_cost=100, growth_rate=0.1, max_level=10, max_exp_base=100, max_exp_growth=10)
        first = repository.train(op, user, 3, **args)
        self.assertEqual(first["status"], "trained", first)
        replay = repository.train(op, user, 3, **args)
        self.assertEqual(replay["status"], "duplicate", replay)
        self.assertEqual(self._user(user)["stone"], 999_700)
        with DatabaseUnitOfWork(player_db, read_only=True) as uow:
            treasure = uow.query_one("SELECT exp,level FROM natal_treasure WHERE user_id=?", (user,))
            self.assertEqual((int(treasure["exp"]), int(treasure["level"])), (3, 0))
        self.assertEqual(self._count("natal_training_operations", "operation_id", op), 1)
        self.assertFalse(player_db.exists())

    # -- sign-in -----------------------------------------------------------

    def test_claim_settles_stone_receipts_ledger_and_audit(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}claim-1"
        outcome = self.application.claim(user_id=user, operation_id=op)

        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(outcome.status, "applied")
        self.assertEqual(self._user(user), {"is_sign": 1, "stone": 1_300_000})
        self.assertEqual(self._count("sign_in_operations", "operation_id", op), 1)
        self.assertEqual(self._count("sign_in_daily", "operation_id", op), 1)
        self.assertEqual(self._ledger(op, "sign_in.claim"), {"status": "applied", "has_result": True})
        self.assertEqual(self._count("operation_audit", "operation_id", op), 1)
        # the effects outbox event was recorded and then delivered
        event = f"{op}:sign_in.claim"
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = OutboxStore().get(uow, event)
        self.assertIsNotNone(row)
        self.assertEqual(row["status"], "sent")
        self.assertEqual(self.effects.signed, [(op, False)])

    def test_the_same_operation_is_replayed_and_paid_once(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}claim-2"
        first = self.application.claim(user_id=user, operation_id=op)
        again = self.application.claim(user_id=user, operation_id=op)

        self.assertTrue(first.ok)
        self.assertTrue(again.ok)
        self.assertTrue(again.replayed)
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._count("operation_audit", "operation_id", op), 1)

    def test_a_second_claim_the_same_day_is_refused_with_its_reason(self) -> None:
        user = f"{PREFIX}u1"
        self.assertTrue(self.application.claim(user_id=user, operation_id=f"{PREFIX}a").ok)
        refused = self.application.claim(user_id=user, operation_id=f"{PREFIX}b")

        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "already_signed")
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._ledger(f"{PREFIX}b", "sign_in.claim")["status"], "rejected")

    def test_an_unknown_player_is_refused_without_writes(self) -> None:
        refused = self.application.claim(user_id=f"{PREFIX}ghost", operation_id=f"{PREFIX}g")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "user_missing")
        self.assertEqual(self._count("sign_in_daily", "operation_id", f"{PREFIX}g"), 0)

    def test_a_balance_beyond_int64_is_credited_exactly(self) -> None:
        user = f"{PREFIX}rich"
        huge = 10 ** 40 + 7
        self._add_user(user, huge)
        outcome = self.application.claim(user_id=user, operation_id=f"{PREFIX}rich-1")
        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(self._user(user)["stone"], huge + 300_000)

    def test_calendar_lists_the_signed_day(self) -> None:
        user = f"{PREFIX}u1"
        self.application.claim(user_id=user, operation_id=f"{PREFIX}cal")
        self.assertIn("12", self.application.calendar_text(user))
        reply = self.application.reply(user_id=user, operation_id=f"{PREFIX}cal")
        self.assertIn("签到", reply.content if hasattr(reply, "content") else str(reply))

    # -- makeup ------------------------------------------------------------

    def test_makeup_charges_the_cost_and_leaves_a_receipt(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}mk-1"
        outcome = self.application.makeup(user_id=user, operation_id=op, business_date="2026-11-03")

        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(self._user(user)["stone"], 900_000)
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            receipt = uow.query_one(
                "SELECT source, stone FROM sign_in_daily WHERE user_id = ? AND business_date = ?",
                (user, "2026-11-03"),
            )
        self.assertEqual(receipt["source"], "makeup")
        self.assertEqual(as_int_like(receipt["stone"]), 0)

    def test_makeup_for_a_day_already_signed_is_refused_and_free(self) -> None:
        user = f"{PREFIX}u1"
        self.assertTrue(self.application.makeup(user_id=user, operation_id=f"{PREFIX}m1", business_date="2026-11-04").ok)
        refused = self.application.makeup(user_id=user, operation_id=f"{PREFIX}m2", business_date="2026-11-04")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "already_signed")
        self.assertEqual(self._user(user)["stone"], 900_000)

    def test_makeup_without_enough_stone_is_refused_and_leaves_the_balance(self) -> None:
        poor = f"{PREFIX}poor"
        self._add_user(poor, 99_999)
        refused = self.application.makeup(user_id=poor, operation_id=f"{PREFIX}m3", business_date="2026-11-05")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "stone_insufficient")
        self.assertEqual(self._user(poor)["stone"], 99_999)
        self.assertEqual(self._count("sign_in_daily", "user_id", poor), 0)

    def test_makeup_charge_guard_never_goes_below_zero_under_a_race(self) -> None:
        """Two makeups for different days with money for one: exactly one is paid."""
        user = f"{PREFIX}tight"
        self._add_user(user, 150_000)
        results: dict[str, object] = {}

        def run(name: str, day: str) -> None:
            try:
                results[name] = self.application.makeup(
                    user_id=user, operation_id=f"{PREFIX}race-{name}", business_date=day
                )
            except Exception as exc:  # a lost race may surface as a conflict
                results[name] = exc

        threads = [
            threading.Thread(target=run, args=("a", "2026-11-06")),
            threading.Thread(target=run, args=("b", "2026-11-07")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        paid = [r for r in results.values() if getattr(r, "ok", False)]
        self.assertEqual(len(paid), 1, results)
        self.assertEqual(self._user(user)["stone"], 50_000)
        self.assertEqual(self._count("sign_in_daily", "user_id", user), 1)

    # -- concurrency -------------------------------------------------------

    def test_two_claims_at_once_credit_the_player_once(self) -> None:
        user = f"{PREFIX}u1"
        results: dict[str, object] = {}

        def run(name: str) -> None:
            try:
                results[name] = self.application.claim(user_id=user, operation_id=f"{PREFIX}par-{name}")
            except Exception as exc:
                results[name] = exc

        threads = [threading.Thread(target=run, args=(name,)) for name in ("a", "b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        self.assertEqual(sum(1 for r in results.values() if getattr(r, "ok", False)), 1, results)
        self.assertEqual(self._user(user), {"is_sign": 1, "stone": 1_300_000})
        self.assertEqual(self._count("sign_in_daily", "user_id", user), 1)

    def test_the_same_operation_twice_at_once_credits_once(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}same"
        results: list[object] = []
        lock = threading.Lock()

        def run() -> None:
            try:
                outcome = self.application.claim(user_id=user, operation_id=op)
            except Exception as exc:
                outcome = exc
            with lock:
                results.append(outcome)

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        self.assertEqual(len(results), 2)
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._count("sign_in_operations", "operation_id", op), 1)
        # whatever the loser saw, it must not have paid
        self.assertLessEqual(sum(1 for r in results if getattr(r, "ok", False) and not r.replayed), 1)


if __name__ == "__main__":
    unittest.main()
