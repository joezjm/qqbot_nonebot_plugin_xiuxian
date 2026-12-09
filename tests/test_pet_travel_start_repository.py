import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetTravelStartSqlRepository
from tests.pet_fixtures import migrate_player
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetTravelStartSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        migrate_player(self.database)
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet VALUES('u',NULL)")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','p',1)")
        self.travel = {"pet_uid": "p", "start_at": 1}

    def tearDown(self) -> None:
        self.temp.cleanup()


