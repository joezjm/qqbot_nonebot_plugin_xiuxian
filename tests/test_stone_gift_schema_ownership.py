"""灵石赠送请求路径的 DDL 收口与降级合同。

`stone_gift_operations` / `stone_gift_limits` 由 `stone_gift.001` / `stone_gift.002`
创建；`StoneGiftRepository` 不再在 `limits()` / `transfer()` 里重复建表。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.stone_gift import migrations as gift_migrations
from nonebot_plugin_xiuxian_2.features.stone_gift.application import StoneGiftApplication
from nonebot_plugin_xiuxian_2.features.stone_gift.domain import StoneGiftRecord
from nonebot_plugin_xiuxian_2.features.stone_gift.repository import StoneGiftRepository
from nonebot_plugin_xiuxian_2.features.stone_gift.schema import (
    LIMITS_COLUMNS,
    OPERATIONS_COLUMNS,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
FEATURE = ROOT / "nonebot_plugin_xiuxian_2" / "features" / "stone_gift"


class GiftFixture:
    def __init__(self, root: Path) -> None:
        self.database = root / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES ('sender', 1000)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('recipient', 100)")

    def migrate(self, *, limits: bool = True) -> "GiftFixture":
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            apply_platform_schema(uow)
            gift_migrations.apply_stone_gift(uow)
            if limits:
                gift_migrations.apply_stone_gift_limits(uow)
        return self

    def balances(self) -> tuple[int, int]:
        with db_backend.connection(self.database) as conn:
            rows = dict(conn.execute("SELECT user_id, stone FROM user_xiuxian").fetchall())
        return int(rows["sender"]), int(rows["recipient"])

    def tables(self) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }

    def columns(self, table: str) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[1])
                for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()
            }


RECORD = StoneGiftRecord(
    operation_id="gift-direct",
    sender_id="sender",
    recipient_id="recipient",
    gross_amount=500,
    net_amount=450,
    fee_amount=50,
)


class StoneGiftSchemaOwnershipTests(unittest.TestCase):


    def test_request_path_has_no_ddl(self) -> None:
        source = (FEATURE / "repository.py").read_text(encoding="utf-8")
        self.assertNotIn("CREATE TABLE", source)
        self.assertNotIn("ALTER TABLE", source)
        self.assertIn("table_ready", source)
        migrations = (FEATURE / "migrations.py").read_text(encoding="utf-8")
        self.assertIn("OPERATIONS_DDL", migrations)
        self.assertIn("LIMITS_DDL", migrations)


if __name__ == "__main__":
    unittest.main()
