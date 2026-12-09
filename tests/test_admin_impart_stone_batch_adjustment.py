from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminImpartStoneBatchAdjustmentService,
)
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import (
    apply_admin_impart_stone_operations,
)
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class AdminImpartStoneBatchAdjustmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game_database = root / "game.db"
        self.impart_database = root / "impart.db"
        with db_backend.transaction(self.game_database) as conn:
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s)",
                (("1",), ("2",), ("3",)),
            )
        with db_backend.transaction(self.impart_database) as conn:
            conn.executemany(
                "INSERT INTO xiuxian_impart VALUES(%s,%s)",
                (("1", 5), ("2", 1)),
            )
        with DatabaseUnitOfWork(self.game_database) as uow:
            apply_admin_impart_stone_operations(uow)
            apply_impart_exact_crystal_game_receipts(uow)
        with DatabaseUnitOfWork(self.impart_database) as uow:
            apply_impart_exact_crystal_balances(uow)
        self.service = AdminImpartStoneBatchAdjustmentService(
            self.game_database, self.impart_database
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def stone(self, user_id):
        with db_backend.connection(self.impart_database) as conn:
            row = conn.execute(
                "SELECT stone_num FROM xiuxian_impart WHERE user_id=%s",
                (str(user_id),),
            ).fetchone()
            return int(row[0]) if row else None

    def adjust(
        self,
        operation="batch",
        user_ids=("1", "2"),
        requested_delta=2,
        **changes,
    ):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_ids=user_ids,
            requested_delta=requested_delta,
            chunk_size=100,
        )
        values.update(changes)
        return self.service.adjust(**values)


if __name__ == "__main__":
    unittest.main()
