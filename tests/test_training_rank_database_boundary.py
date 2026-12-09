"""Live training rank needs only player data, preserving the attached cold read."""
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import TrainingLeaderboardSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache


class TrainingRankDatabaseBoundaryTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.game = Path(self.temp.name) / "game.db"
        self.player = Path(self.temp.name) / "player.db"
        self.huge = 10**100
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            rows = (("viewer", self.huge + 1, "2"), ("viewer", self.huge + 100, "100"),
                    ("rival", self.huge + 10, "3"), ("tie", self.huge + 1, "2"),
                    ("zero", 0, "0"), ("negative", -1, "-1"), (None, self.huge + 500, "500"),
                    (" ", self.huge + 600, "600"))
            uow.executemany("INSERT INTO training VALUES(?,?,?)",
                            ((actor, bind_sqlite_param(value, exact=True), completed)
                             for actor, value, completed in rows))
        self.repository = TrainingLeaderboardSqlRepository(self.game, self.player)


