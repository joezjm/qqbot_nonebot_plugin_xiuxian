import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.natal_treasure.training_repository import NatalTrainingSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.natal_treasure.migrations import apply_natal_treasure_operations


class NatalTrainingSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u',10000000)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO natal_treasure VALUES('u',1,0,0,100)")

        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_natal_treasure_operations(uow)

    def tearDown(self):
        self.temp.cleanup()

    def call(self, operation_id, amount=5):
        return NatalTrainingSqlRepository(self.game, self.player).train(operation_id, 'u', amount, base_cost=1000000, growth_rate=0.5, max_level=10, max_exp_base=100, max_exp_growth=50)


