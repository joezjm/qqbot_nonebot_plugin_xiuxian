from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.buff.migrations import (
    apply_partner_token_operations,
    apply_partner_token_usage,
)
from nonebot_plugin_xiuxian_2.features.buff.partner_token_application import (
    PartnerTokenUseApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class PartnerTokenUseApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO back VALUES('u',9001,5,2)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_partner_token_operations(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_partner_token_usage(uow)
            uow.execute("INSERT INTO partner_two_exp_usage(user_id,used_count) VALUES('u',3)")
        self.application = PartnerTokenUseApplication(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self) -> tuple[tuple[int, int], int]:
        with db_backend.connection(self.game) as conn:
            item = conn.execute(
                "SELECT goods_num,bind_num FROM back WHERE user_id='u'"
            ).fetchone()
        with db_backend.connection(self.player) as conn:
            usage = conn.execute(
                "SELECT used_count FROM partner_two_exp_usage WHERE user_id='u'"
            ).fetchone()[0]
        return tuple(item), int(usage)

    def apply(
        self,
        operation_id: str = "op",
        *,
        requested: int = 2,
        items: int = 5,
        used: int = 3,
    ):
        return self.application.apply(
            operation_id,
            "u",
            9001,
            requested_count=requested,
            expected_item_count=items,
            expected_used_count=used,
        )


if __name__ == "__main__":
    unittest.main()
