import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.natal_treasure.reawaken_repository import NatalReawakenSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.natal_treasure.migrations import apply_natal_treasure_operations


class NatalReawakenSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO back VALUES('u',20009,'神秘经书','神物',2,0)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO natal_treasure VALUES('u',1,'旧法宝',5,50,600,1,0.1,1,2,0.2,3,3,0.3,2,1,2,3,4,5,1,'{}','{}')")
        self.configs = {1: (0.1, 0.2), 2: (0.3, 0.4)}
        self.names = {1: ('一号',), 2: ('二号',)}

        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_natal_treasure_operations(uow)

    def tearDown(self):
        self.temp.cleanup()

    def call(self, operation_id, cost=1, max_goods=1000):
        return NatalReawakenSqlRepository(self.game, self.player).reawaken(operation_id, 'u', 20009, '神秘经书', '神物', cost, 3, max_goods, self.configs, self.names, {2}, 7)


