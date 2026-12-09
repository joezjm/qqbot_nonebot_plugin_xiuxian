from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dufang.migrations import (
    apply_dufang_player_receipts,
    apply_dufang_share_player,
    apply_dufang_sharing_preferences,
)
from nonebot_plugin_xiuxian_2.features.dufang.player_stats_repository import DufangPlayerStatsSqlRepository
from nonebot_plugin_xiuxian_2.features.dufang.sharing_preferences_repository import DufangSharingPreferencesSqlRepository


class DufangSharingPreferencesRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        self.repository = DufangSharingPreferencesSqlRepository(self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def migrate(self) -> None:
        with DatabaseUnitOfWork(self.player) as uow:
            apply_dufang_sharing_preferences(uow)


if __name__ == "__main__":
    unittest.main()
