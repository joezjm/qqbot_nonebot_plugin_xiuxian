from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.illusion.application import IllusionApplication
from nonebot_plugin_xiuxian_2.features.illusion.migrations import apply_illusion, apply_illusion_state
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class IllusionApplicationTest(unittest.TestCase):
    def test_manifest_tracks_registered_state_migration(self) -> None:
        from nonebot_plugin_xiuxian_2.features.illusion.manifest import FEATURE

        self.assertEqual(FEATURE.migration_version, "illusion.002")

    def _database(self, directory: str) -> Path:
        database = Path(directory) / "game.db"
        with DatabaseUnitOfWork(database) as uow:
            OperationLedger().ensure_schema(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES ('u', 0, 0)")
            uow.execute("SELECT 1")
            apply_illusion(uow)
            apply_illusion_state(uow)
        return database

    @staticmethod
    def _request(**overrides):
        request = {
            "action": "choose",
            "period": "2026-09-12",
            "question_index": 0,
            "choice_index": 0,
            "selected_option": "option",
            "stone": 1,
            "exp": 2,
            "item": None,
            "max_goods_num": 99,
        }
        request.update(overrides)
        return request


if __name__ == "__main__":
    unittest.main()
