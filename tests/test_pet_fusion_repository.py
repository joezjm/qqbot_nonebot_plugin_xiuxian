import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetFusionBreakthroughSqlRepository
from tests.pet_fixtures import migrate_player
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetFusionBreakthroughSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        migrate_player(self.database)
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','main','fox',4,100,500,'old',1)")
            uow.execute("INSERT INTO player_pet_item VALUES('u','body','fox',1,0,0,'body-skill',0)")
        self.main = ("main", "fox", 4, 100, 500, "old", 1)
        self.materials = [("body", "fox", 1, 0, 0, "body-skill", 0)]

    def tearDown(self):
        self.temp.cleanup()


