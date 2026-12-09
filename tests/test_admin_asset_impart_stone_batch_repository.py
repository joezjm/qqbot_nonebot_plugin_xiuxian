from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.impart_stone_batch_repository import AdminImpartStoneBatchSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import (
    apply_admin_impart_stone_batch,
    apply_admin_impart_stone_operations,
    apply_admin_stone_adjustment,
)
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
)


class AdminImpartStoneBatchRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.impart = root / "impart.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.executemany(
                "INSERT INTO user_xiuxian(user_id) VALUES(?)",
                (("a",), ("b",), ("c",)),
            )
            apply_admin_stone_adjustment(uow)
            apply_admin_impart_stone_operations(uow)
            apply_admin_impart_stone_batch(uow)
            apply_impart_exact_crystal_game_receipts(uow)
        with DatabaseUnitOfWork(self.impart) as uow:
            uow.executemany(
                "INSERT INTO xiuxian_impart(user_id,stone_num) VALUES(?,?)",
                (("a", 5), ("b", 1)),
            )
            apply_impart_exact_crystal_balances(uow)
        self.repository = AdminImpartStoneBatchSqlRepository(self.game, self.impart)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def stone(self, user_id: str) -> int | None:
        with DatabaseUnitOfWork(self.impart, read_only=True) as uow:
            row = uow.query_one(
                "SELECT stone_num FROM xiuxian_impart WHERE user_id=?", (user_id,)
            )
        return int(row["stone_num"]) if row is not None else None

    def adjust(self, operation_id: str = "batch", delta: int = 2, **kwargs):
        return self.repository.adjust(
            operation_id, "admin", delta, **kwargs
        )


if __name__ == "__main__":
    unittest.main()
