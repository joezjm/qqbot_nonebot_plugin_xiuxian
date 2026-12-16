"""91-core-runtime.sql 末尾的条件唯一升级段：在旧的整列唯一结构上执行后结构正确，重复执行不变。

原 SQLite 的 ``UNIQUE(col) WHERE 条件`` 曾被建成整列唯一，第二条已结算的拍卖会报 1062。
升级段给表补一个普通的标记列、按业务列回填已有行、删掉旧索引、在标记列上建普通唯一索引。
"""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from mysql import connector

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import read_settings, schema_for
from tests.test_single_active_flag_indexes import CASES, _insert

SQL_FILE = (
    Path(__file__).parent.parent / "nonebot_plugin_xiuxian_2/infrastructure/database/schema/91-core-runtime.sql"
)
MARKER = "-- 条件唯一"
# 旧结构里整列唯一的索引（表, 索引名）-> 列。
OLD_COLUMNS = {
    ("auction_sessions", "auction_one_active_session"): "`status`",
    ("admin_qqid_batches", "admin_qqid_single_active"): "`status`",
    ("admin_stone_batch_operations", "admin_stone_batch_single_running_idx"): "`operator_id`,`requested_delta`",
    ("void_realm_runs", "void_realm_one_active_run"): "`owner`",
    ("partner_cultivation_invites", "partner_invite_pending_inviter"): "`inviter_id`",
    ("partner_cultivation_invites", "partner_invite_pending_target"): "`target_id`",
}


def _installer_statements():
    """安装器导入建库 SQL 时用的切分函数，直接取自 install.sh 的内嵌 Python。

    测试必须和安装器走同一条逻辑：``PREPARE …; EXECUTE …; DEALLOCATE …;`` 是一行三条
    语句，按行尾分号拆会让 EXECUTE 根本不执行。
    """
    source = (Path(__file__).parent.parent / "scripts" / "install.sh").read_text(encoding="utf-8")
    body = source[source.index("def statements(path):"):source.index("def qualified(statement):")]
    namespace: dict = {"re": re}
    exec(compile("from __future__ import annotations\n" + body, "install.sh:statements", "exec"), namespace)
    return namespace["statements"]


def _upgrade_statements() -> list[str]:
    """只取升级段（从它前面的 USE 到文件末尾）；库名换成测试前缀，和安装器的导入方式一致。"""
    raw = SQL_FILE.read_text(encoding="utf-8")
    start = raw.rindex("USE `", 0, raw.index(MARKER))
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        handle.write(raw[start:])
        path = Path(handle.name)
    try:
        statements = [item for item in _installer_statements()(path) if item]
    finally:
        path.unlink()
    aliases = {"game_data": "game_db", "player_data": "player.db"}  # 基础库名 -> 单元工作用的逻辑库名
    return [
        re.sub(r"^USE `(\w+)`", lambda match: f"USE `{schema_for(aliases[match.group(1)])[0]}`", item, count=1)
        for item in statements
    ]


def _rows(cursor, sql: str, params: tuple = ()) -> list[dict]:
    cursor.execute(sql, params)
    assert cursor.description is not None, f"statement returned no result description: {sql[:80]!r}"
    names = [column[0].lower() for column in cursor.description]
    return [
        dict(zip(names, [value.decode("utf-8") if isinstance(value, bytes) else value for value in row]))
        for row in cursor.fetchall()
    ]


class _Mysql:
    """和 mysql 客户端执行该文件一样：单连接顺序执行，靠 USE 切库。DDL 不进单元工作。"""

    def __init__(self) -> None:
        options = {
            key: value
            for key, value in read_settings().items()
            if value is not None and key not in ("get_timeout", "autocommit")
        }
        self.connection = connector.connect(**options, autocommit=True)
        self.cursor = self.connection.cursor()

    def close(self) -> None:
        self.connection.close()

    def use(self, database: str) -> None:
        self.run(f"USE `{schema_for(database)[0]}`")
        self.cursor.fetchall()

    def run(self, statement: str) -> None:
        self.cursor.execute(statement)
        try:
            self.cursor.fetchall()
        except Exception:  # noqa: BLE001 - DDL 不返回结果集
            pass


class CoreRuntimePartialUniqueUpgradeTests(unittest.TestCase):
    maxDiff = None

    def _structure(self, mysql: _Mysql, table: str) -> dict:
        return {
            "indexes": sorted(
                (row["key_name"], int(row["seq_in_index"]), row["column_name"])
                for row in _rows(mysql.cursor, f"SHOW INDEX FROM `{table}`")
            ),
            "flags": [
                (row["field"], row["extra"])
                for row in _rows(mysql.cursor, f"SHOW COLUMNS FROM `{table}`")
                if row["field"].endswith("_flag")
            ],
        }

    def test_old_structure_is_repaired_and_the_segment_is_idempotent(self) -> None:
        statements = _upgrade_statements()
        self.assertGreaterEqual(len(statements), 20)
        mysql = _Mysql()
        try:
            # 1) 还原成旧结构（没有标记列，索引是整列唯一），并各留一条已结束的行。
            for database, table, primary_key, flag, index, _, _, _, finished in CASES:
                mysql.use(database)
                mysql.run(f"DELETE FROM `{table}`")
                if any(row["key_name"] == index for row in _rows(mysql.cursor, f"SHOW INDEX FROM `{table}`")):
                    mysql.run(f"DROP INDEX `{index}` ON `{table}`")
                if any(row["field"] == flag for row in _rows(mysql.cursor, f"SHOW COLUMNS FROM `{table}`")):
                    mysql.run(f"ALTER TABLE `{table}` DROP COLUMN `{flag}`")
                mysql.run(f"CREATE UNIQUE INDEX `{index}` ON `{table}` ({OLD_COLUMNS[(table, index)]})")
                with DatabaseUnitOfWork(database) as uow:
                    _insert(uow, table, primary_key, dict(finished))
                    uow.commit()

            # 2) 执行升级段。
            for statement in statements:
                mysql.run(statement)

            # 3) 普通标记列 + 普通唯一索引；原 1062 场景放行；进行中仍然唯一；回填正确。
            before: dict[str, dict] = {}
            for database, table, primary_key, flag, index, leading, _, active, finished in CASES:
                with self.subTest(database=database, table=table):
                    mysql.use(database)
                    structure = self._structure(mysql, table)
                    before[table] = structure
                    parts = sorted((name, position, column) for name, position, column in structure["indexes"] if name == index)
                    self.assertEqual([column for _, _, column in parts], [*leading, flag])
                    self.assertEqual(structure["flags"], [(flag, "")])

                    with DatabaseUnitOfWork(database) as uow:
                        _insert(uow, table, primary_key, {**finished, flag: None})  # 第二条已结束：原 1062 场景
                        _insert(uow, table, primary_key, {**active, flag: 1})
                        uow.commit()
                    with self.assertRaises(Exception) as caught, DatabaseUnitOfWork(database) as uow:
                        _insert(uow, table, primary_key, {**active, flag: 1})
                        uow.commit()
                    self.assertIn("1062", str(caught.exception))

                    marked = _rows(mysql.cursor, f"SELECT COUNT(*) AS n FROM `{table}` WHERE `{flag}` = 1")[0]["n"]
                    self.assertEqual(int(marked), 1, "回填只给进行中的行打标记")

            # 4) 重复执行：结构不变。
            for statement in statements:
                mysql.run(statement)
            for database, table, *_ in CASES:
                with self.subTest(database=database, table=table, step="rerun"):
                    mysql.use(database)
                    self.assertEqual(self._structure(mysql, table), before[table])
        finally:
            mysql.close()


class CoreRuntimeGuardsTargetTheSelectedSchemaTests(unittest.TestCase):
    """91 号文件的守卫按 ``DATABASE()`` 查表，所以每条守卫查询的表必须在它前面最近的 ``USE`` 所选的库里。

    否则守卫恒为假，语句变成 ``SELECT 1``：导入成功、什么都没补，启动时才报“缺少热点索引”。
    """

    DIR = SQL_FILE.parent
    # 建表文件 -> 库名
    SCHEMAS = {
        "10-game_data.sql": "game_data",
        "20-player_data.sql": "player_data",
        "30-trade_data.sql": "trade_data",
        "40-impart_data.sql": "impart_data",
        "50-message_data.sql": "message_data",
    }

    def test_every_guard_finds_its_table_in_the_selected_schema(self) -> None:
        tables: dict[str, set[str]] = {name: set() for name in self.SCHEMAS.values()}
        for filename, schema in self.SCHEMAS.items():
            text = (self.DIR / filename).read_text(encoding="utf-8")
            tables[schema] |= set(re.findall(r"CREATE TABLE IF NOT EXISTS `(\w+)`", text))
        core = SQL_FILE.read_text(encoding="utf-8")
        tables["game_data"] |= set(re.findall(r"CREATE TABLE IF NOT EXISTS `(\w+)`", core))
        for copy in (SQL_FILE, self._backup_copy()):
            tables["game_data"] |= set(re.findall(r"CREATE TABLE IF NOT EXISTS `(\w+)`", copy.read_text(encoding="utf-8")))

        current: str | None = None
        statements: list[str] = []
        for copy in (SQL_FILE, self._backup_copy()):
            raw = copy.read_text(encoding="utf-8")
            with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
                handle.write(raw)
                path = Path(handle.name)
            try:
                statements.extend(item for item in _installer_statements()(path) if item)
            finally:
                path.unlink()
            # 每个副本都从自己的第一个 USE 开始；最后一个 USE 留给下一个副本之前重置。
            statements.append("__reset__")
        problems: list[str] = []
        for statement in statements:
            if statement == "__reset__":
                current = None
                continue
            use = re.match(r"USE `(\w+)`", statement)
            if use:
                current = use.group(1)
                continue
            if current is None:
                continue  # 第一个 USE 之前只有 SET NAMES 之类的设置语句
            tables_here = set(re.findall(r"table_name = '(\w+)'", statement))
            if not tables_here:
                continue
            if current not in tables:
                problems.append(f"USE 了未知的库 {current}")
                continue
            for table in tables_here:
                if table not in tables[current]:
                    problems.append(f"{current} 里没有 {table}: {statement[:70]!r}")
        self.assertEqual([], problems)

    def test_the_two_copies_of_the_file_are_identical(self) -> None:
        backup = self._backup_copy()
        normalise = lambda text: text.replace("\r\n", "\n")  # noqa: E731
        self.assertEqual(normalise(backup.read_text(encoding="utf-8")), normalise(SQL_FILE.read_text(encoding="utf-8")))

    @staticmethod
    def _backup_copy() -> Path:
        """安装器实际导入的那份（docs-bk）；包内 SQL 是给运行期参照的副本。"""
        return SQL_FILE.parents[4] / "docs-bk/database-info/mysql-db/91-core-runtime.sql"


if __name__ == "__main__":
    unittest.main()
