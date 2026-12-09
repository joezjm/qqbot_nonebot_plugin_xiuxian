import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()
from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetHatchService
from tests.test_db_backend import db_backend


class PetHatchServiceTests(unittest.TestCase):

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        r = Path(self.t.name)
        self.g = r / "g"
        self.p = r / "p"
        with db_backend.transaction(self.g) as c:
            c.execute("SELECT 1")
            c.execute("INSERT INTO user_xiuxian VALUES('u',100)")
        with db_backend.transaction(self.p) as c:
            c.execute(
                "SELECT 1"


            )
            c.execute("INSERT INTO player_pet VALUES('u','',0,0,NULL)")
            c.execute(
                "SELECT 1"


            )
        self.s = PetHatchService(self.g, self.p)
        self.pet = {
            "uid": "x",
            "pet_id": "1",
            "stars": 1,
            "exp": 0,
            "total_exp": 0,
            "skill": {},
        }

    def tearDown(self):
        self.t.cleanup()

    def call(self, op="o", stone=100, pet=None, meta=None):
        pet = pet or self.pet
        meta = meta if meta is not None else ["", 0, 0, None]
        return self.s.hatch(op, "u", stone, 10, meta, [(pet, True)], ["x", 1, 0], 10)


if __name__ == "__main__":
    unittest.main()
