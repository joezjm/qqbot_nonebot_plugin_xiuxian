import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.tasks.migrations import apply_task_progress
from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_normal_training_game, apply_normal_training_player
from nonebot_plugin_xiuxian_2.features.buff.training_complete_repository import NormalTrainingCompleteSqlRepository
from nonebot_plugin_xiuxian_2.features.buff.training_start_repository import NormalTrainingStartSqlRepository
from tests.test_db_backend import db_backend


class FixedClock:
    def now(self):
        return datetime(2026, 1, 4, 12, 0)


class NormalTrainingLifecycleApplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?)",
                [("cultivator", 100, 50, 1, 2, 3, 4), ("miner", 0, 20, 0, 0, 0, 0)],
            )
            conn.executemany(
                "INSERT INTO user_cd VALUES(?,0,0,NULL)",
                [("cultivator",), ("miner",)],
            )
        with DatabaseUnitOfWork(self.game) as uow:
            OperationLedger(clock=FixedClock()).ensure_schema(uow)
            apply_normal_training_game(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_normal_training_player(uow)
            apply_task_progress(uow)
        self.application = BuffApplication(
            self.game, self.player, clock=FixedClock()
        )

    def tearDown(self):
        self.temp.cleanup()


class NormalTrainingLifecycleSchemaTests(unittest.TestCase):
    pass