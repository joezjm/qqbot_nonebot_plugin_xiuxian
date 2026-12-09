from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.features.training.application import TrainingApplication
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import TrainingLeaderboardSqlRepository


class TrainingLeaderboardRepositoryTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game_database = root / "game.db"
        self.player_database = root / "player.db"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_xiuxian(user_id,user_name) VALUES(?,?)",
                (("u1", "甲"), ("u2", "乙"), ("viewer", "道友")),
            )
        with db_backend.transaction(self.player_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO training(user_id,completed,points) VALUES(?,?,?)",
                (("u1", 10, 100), ("u2", 9, 90), ("viewer", 8, 80)),
            )
        self.repository = TrainingLeaderboardSqlRepository(
            self.game_database, self.player_database
        )


if __name__ == "__main__":
    unittest.main()
