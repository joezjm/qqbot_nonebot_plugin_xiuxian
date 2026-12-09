import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import OrdinaryTribulationService
from tests.test_db_backend import db_backend


def test_breakthrough_facade_defers_ordinary_tribulation_service_construction():
    breakthrough = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.breakthrough_tribulation"
    )
    assert breakthrough._ordinary_tribulation_service_instance is None


class OrdinaryTribulationServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES('u','元婴境圆满',1000,10)")
            conn.execute("INSERT INTO user_tribulation VALUES('u',40,2,NULL,NULL)")
            conn.execute("INSERT INTO back VALUES('u',1996,1,1,0,0,NULL,NULL)")
        self.service = OrdinaryTribulationService(self.game, self.player)

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
