import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetActiveSwitchService
from tests.test_db_backend import db_backend


class PetActiveSwitchServiceTest(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet VALUES('u','old','old')")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet_item VALUES('u','old',1,0)")
            conn.execute("INSERT INTO player_pet_item VALUES('u','new',0,0)")
        self.service = PetActiveSwitchService(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()


