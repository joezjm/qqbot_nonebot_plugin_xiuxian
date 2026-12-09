"""Live standing and natal projections reuse handles without caching player values."""
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
from types import SimpleNamespace
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

import nonebot

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init(command_start={"", "/"}, log_level="ERROR")

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import register_numeric_functions
from nonebot_plugin_xiuxian_2.features.activity import read_model_repository as activity
from nonebot_plugin_xiuxian_2.features.base.indexed_ranking import BOSS_INTEGRAL_RANK_INDEX, TRAINING_RANK_INDEXES
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.features.boss import integral_repository as boss
from nonebot_plugin_xiuxian_2.features.info import profile_repository
from nonebot_plugin_xiuxian_2.features.title import application as title
from nonebot_plugin_xiuxian_2.features.training import leaderboard_repository as training
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as database
from nonebot_plugin_xiuxian_2.features.natal_treasure import natal_data
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class RankDisplayReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.game = Path(directory.name) / "game.db"
        self.player = self.game.with_name("player.db")
        self.write(self.game, [
            "SELECT 1",
            "INSERT INTO user_xiuxian VALUES('a','Alpha',100,200)",
            "SELECT 1",
            "INSERT INTO activity_user VALUES('a',3,5,'2026-01-01'),('b',4,6,'2026-01-01')",
            "SELECT 1",
            "INSERT INTO activity_boss_damage VALUES('boss','a',100),('boss','b',200)",
        ])
        self.write(self.player, [
            "SELECT 1",
            "INSERT INTO title VALUES('a','[\"1\"]','1')",
            "SELECT 1",
            "INSERT INTO natal_treasure VALUES('a',1,'Original',3)",
            "SELECT 1",
            "INSERT INTO boss_limit VALUES('a',100),('b',200)",
            BOSS_INTEGRAL_RANK_INDEX.create_sql,
            "SELECT 1",
            "INSERT INTO training VALUES('a',10,1),('b',20,2)",
            TRAINING_RANK_INDEXES['points'].create_sql,
        ])
        self.game_owner, self.player_owner = database.ReadOnlyConnectionOwner(), database.ReadOnlyConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.addCleanup(self.game_owner.close)
        self.addCleanup(self.player_owner.close)
        self.stack.enter_context(patch.object(activity, "LIVE_PROJECTION_READ_OWNER", self.game_owner))
        self.stack.enter_context(patch.object(profile_repository, "LIVE_PROJECTION_READ_OWNER", self.game_owner))
        self.stack.enter_context(patch.object(natal_data, "PLAYER_PROJECTION_READ_OWNER", self.player_owner))
        self.stack.enter_context(patch.object(title, "PLAYER_PROJECTION_READ_OWNER", self.player_owner))
        self.stack.enter_context(patch.object(boss, "PLAYER_PROJECTION_READ_OWNER", self.player_owner))
        self.stack.enter_context(patch.object(training, "PLAYER_PROJECTION_READ_OWNER", self.player_owner))
        self.stack.enter_context(patch.object(natal_data, "get_paths", return_value=SimpleNamespace(player_db=self.player)))
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.repository = activity.ActivityReadModelSqlRepository(self.game)

    @staticmethod
    def write(path, statements):
        connection = REAL_CONNECT(path)
        try:
            register_numeric_functions(connection)
            for sql in statements:
                connection.execute(sql)
            connection.commit()
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
