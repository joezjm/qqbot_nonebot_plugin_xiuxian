import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetActiveSwitchSqlRepository
from tests.pet_fixtures import migrate_player
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetActiveSwitchSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        migrate_player(self.database)
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet VALUES('u','old','old')")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','old',1,0)")
            uow.execute("INSERT INTO player_pet_item VALUES('u','new',0,0)")

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
