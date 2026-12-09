from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from threading import RLock
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.arena.state_repository import ArenaStateRepository
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_state
from nonebot_plugin_xiuxian_2.features.boss.integral_repository import BossIntegralSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.scheduled_material_repository import SectScheduledMaterialSqlRepository
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import TrainingLeaderboardSqlRepository
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_state
from nonebot_plugin_xiuxian_2.features.training.state_repository import TrainingStateRepository
from nonebot_plugin_xiuxian_2.features.tower.migrations import apply_tower_state
from nonebot_plugin_xiuxian_2.features.tower.state_repository import TowerStateRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class LegacyNumericReadModelsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.game = Path(self.temp.name) / 'game.db'
        self.player = Path(self.temp.name) / 'player.db'

    def boss(self, affinity='TEXT'):
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.executemany('INSERT INTO boss_limit VALUES(?,?)', [
                ('small', '9'), ('science', '1e3'),
                ('large', '100000000000000000001'), ('larger', '100000000000000000002'),
                ('larger', '900000000000000000000'), ('zero', None),
            ])
        return BossIntegralSqlRepository(self.player)

    def snapshot(self):
        result = []
        for database in (self.game, self.player):
            if database.exists():
                with mysql_client.connect(database) as conn:
                    result.append(list(conn.iterdump()))
        return result


    def sect(self, affinity='INTEGER'):
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("SELECT 1")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO sects VALUES(1,'owner',120,50,1)")
        return SectScheduledMaterialSqlRepository(self.game)


if __name__ == '__main__':
    unittest.main()
