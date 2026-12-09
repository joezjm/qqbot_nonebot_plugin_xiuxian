import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.natal_treasure.engraving_repository import NatalEngravingSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.natal_treasure.migrations import apply_natal_treasure_operations


class NatalEngravingSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name); self.game = root / "game.db"; self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO back VALUES('u',20009,2)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO natal_treasure VALUES('u',1,1,0.1,1,0,0,0,0,0,0)")

        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_natal_treasure_operations(uow)

    def tearDown(self): self.temp.cleanup()


