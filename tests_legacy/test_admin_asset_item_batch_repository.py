from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.item_batch_repository import AdminItemBatchSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import (
    apply_admin_item_batch,
    apply_admin_item_destroy,
    apply_admin_item_grant,
    apply_admin_stone_adjustment,
)


class AdminItemBatchRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.executemany(
                "INSERT INTO user_xiuxian(user_id) VALUES(?)",
                (("a",), ("b",), ("c",)),
            )
            apply_admin_stone_adjustment(uow)
            apply_admin_item_grant(uow)
            apply_admin_item_destroy(uow)
            apply_admin_item_batch(uow)
        self.repository = AdminItemBatchSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def adjust(self, operation_id="batch", action="grant", **kwargs):
        values = {
            "operator_id": "admin",
            "item_id": 7,
            "item_name": "pill",
            "item_type": "medicine",
            "quantity": 2,
            "max_goods_num": 20 if action == "grant" else 0,
        }
        values.update(kwargs)
        return self.repository.adjust(action, operation_id, **values)

    def rows(self, query: str, params=()):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all(query, params)


    def test_chunk_size_is_capped_by_repository(self) -> None:
        with patch.object(AdminItemBatchSqlRepository, "max_chunk_size", 1):
            result = self.adjust("bounded", chunk_size=10000)
        self.assertEqual((result.total, result.completed), (3, 1))


    def test_item_batch_migration_is_idempotent(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            apply_admin_item_batch(uow)
        names = {row["name"] for row in self.rows("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue(
            {
                "admin_item_batch_operations",
                "admin_item_batch_targets",
                "admin_item_batch_grant_operations",
                "admin_item_batch_grant_progress",
            }.issubset(names)
        )


__all__ = ["AdminItemBatchRepositoryTests"]
