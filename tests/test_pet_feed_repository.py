import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetFeedSqlRepository
from tests.pet_fixtures import migrate_game
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetFeedSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        migrate_game(self.game)
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO back VALUES('u',1,3)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','p',1,2,3,1,0)")

    def tearDown(self) -> None:
        self.temp.cleanup()


