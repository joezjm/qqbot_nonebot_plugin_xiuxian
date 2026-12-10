"""世界首领惩罚/状态表的 schema 归属与 fail-closed 合同。

审计结论：`WorldBossPunishmentSqlRepository` 原先在 `snapshot`、`get_result`、`punish`
共四处 `CREATE TABLE IF NOT EXISTS`（`world_boss_state`、`world_boss_punishment_operations`）。
现在 `boss.007` 是唯一创建者，请求路径只校验：

- 写路径 `punish` 缺表/缺列返回 `schema_missing`，不改变首领状态、不写回执；
- 读路径 `snapshot` 降级为 `([], 0)`，`get_result` 返回 `None`。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_punishment_operations
from nonebot_plugin_xiuxian_2.features.boss.punishment_repository import (
    WorldBossPunishmentSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.boss.schema import (
    PUNISHMENT_OPERATION_COLUMNS,
    SCHEMA_MISSING,
    STATE_COLUMNS,
    TABLE_COLUMNS,
    columns,
    table_ready,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT / "nonebot_plugin_xiuxian_2" / "features" / "boss" / "punishment_repository.py"


class MigrationOwnershipTests(unittest.TestCase):
    def test_migration_builds_both_tables(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "game.db"
            with DatabaseUnitOfWork(str(database), immediate=True) as uow:
                apply_boss_punishment_operations(uow)
            with DatabaseUnitOfWork(str(database), read_only=True) as uow:
                for table, required in TABLE_COLUMNS.items():
                    self.assertTrue(table_ready(uow, table, required), table)

    def test_migration_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "game.db"
            with DatabaseUnitOfWork(str(database), immediate=True) as uow:
                apply_boss_punishment_operations(uow)
            with DatabaseUnitOfWork(str(database), read_only=True) as uow:
                before = {table: columns(uow, table) for table in TABLE_COLUMNS}
            with DatabaseUnitOfWork(str(database), immediate=True) as uow:
                apply_boss_punishment_operations(uow)
            with DatabaseUnitOfWork(str(database), read_only=True) as uow:
                after = {table: columns(uow, table) for table in TABLE_COLUMNS}
            self.assertEqual(before, after)


class NoRequestPathDdlTests(unittest.TestCase):
    def test_repository_never_creates_or_alters_tables(self) -> None:
        source = REPOSITORY.read_text(encoding="utf-8")
        self.assertNotIn("CREATE TABLE", source)
        self.assertNotIn("ALTER TABLE", source)
        self.assertIn("table_ready", source)
        self.assertIn("SCHEMA_MISSING", source)


if __name__ == "__main__":
    unittest.main()
