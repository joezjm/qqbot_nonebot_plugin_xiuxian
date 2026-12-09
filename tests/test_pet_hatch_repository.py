import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.repository import PetHatchSqlRepository
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_hatch
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PetHatchSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            apply_pet_hatch(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u',100)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet VALUES('u','',0,0,NULL)")
            uow.execute("SELECT 1")
        self.pet = {"uid": "x", "pet_id": "1", "stars": 1, "exp": 0, "total_exp": 0, "skill": {}}

    def tearDown(self) -> None:
        self.temp.cleanup()


