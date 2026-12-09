import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetReleaseSqlRepository
from tests.pet_fixtures import migrate_game
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetReleaseSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        migrate_game(self.game)
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet VALUES('u','active','active')")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','active',1000,1)")
            uow.execute("INSERT INTO player_pet_item VALUES('u','bag',2000,0)")

    def tearDown(self) -> None:
        self.temp.cleanup()


