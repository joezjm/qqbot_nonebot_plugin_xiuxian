import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetSkillRerollSqlRepository
from tests.pet_fixtures import migrate_game
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetSkillRerollSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        migrate_game(self.game)
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO back VALUES('u',9,2)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','p','fox',5,2,50,'old',1,0)")
        self.snapshot = ("p", "fox", 5, 2, 50, "old", 1)

    def tearDown(self):
        self.temp.cleanup()


