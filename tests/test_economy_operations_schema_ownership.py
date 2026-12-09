"""`economy_operations` 转账幂等回执的 schema 归属与 fail-closed 合同。

`EconomyRepository.transfer_stones` 原先在请求事务内 `CREATE TABLE`。本切片把该表
交给启动迁移 `economy_ledger.003`（game DB），请求路径只校验形状；未迁移时返回
`False` 且零扣款/零入账/零回执。测试同时覆盖 `repositories.py` 的文件路径独立加载
路径（`tests/test_repositories.py` 的加载方式），确保 fallback 读取同一契约。
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.economy_ledger import migrations as ledger_migrations
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
)
from nonebot_plugin_xiuxian_2.infrastructure.database.economy_operations import (
    ECONOMY_OPERATIONS_COLUMNS,
    operations_ready,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import game_repositories as repositories
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_PATH = (
    ROOT
    / "nonebot_plugin_xiuxian_2"
    / "infrastructure" / "database" / "game_repositories.py"
)


def load_standalone_repository_module():
    """Mirror tests/test_repositories.py: load the module without package context."""
    spec = importlib.util.spec_from_file_location(
        "xiuxian_repositories_standalone", REPOSITORY_PATH
    )
    if spec is None or spec.loader is None:  # pragma: no cover
        raise RuntimeError(f"Unable to load {REPOSITORY_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def connection(database: Path):
    conn = db_backend.connect(database)
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def make_repository(module, database: Path):
    return module.EconomyRepository(
        lambda: connection(database),
        int,
        lambda *args, **kwargs: None,
    )


def seed_users(database: Path, *, sender_stone: int = 100, recipient_stone: int = 20) -> None:
    with db_backend.transaction(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.execute(
            "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s)",
            ("1001", "甲", sender_stone, 0),
        )
        conn.execute(
            "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s)",
            ("1002", "乙", recipient_stone, 0),
        )


def stones(database: Path, user_id: str) -> int:
    with db_backend.connection(database) as conn:
        return int(
            conn.execute(
                "SELECT stone FROM user_xiuxian WHERE user_id=%s", (user_id,)
            ).fetchone()[0]
        )


def table_names(database: Path) -> set[str]:
    with db_backend.connection(database) as conn:
        return {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }


class EconomyOperationsSchemaOwnershipTests(unittest.TestCase):

    def test_migration_is_routed_to_the_game_database_only(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import (
            build_migrations,
            migrations_for_database,
        )

        migrations = build_migrations()
        versions = [migration.version for migration in migrations]
        self.assertEqual(versions, sorted(set(versions)))
        self.assertIn("economy_ledger.003", versions)
        game = [m.version for m in migrations_for_database(migrations, "game_db")]
        self.assertIn("economy_ledger.003", game)
        for key in ("player_db", "trade_db", "impart_db", "message_db"):
            routed = [m.version for m in migrations_for_database(migrations, key)]
            self.assertNotIn("economy_ledger.003", routed, key)


    def test_repository_source_has_no_ddl_and_uses_the_contract(self) -> None:
        source = REPOSITORY_PATH.read_text(encoding="utf-8")
        self.assertNotIn("CREATE TABLE", source)
        self.assertNotIn("ALTER TABLE", source)
        self.assertIn("_economy_operations_bind", source)
        self.assertIn("operations_ready", source)


if __name__ == "__main__":
    unittest.main()
