from __future__ import annotations

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import (  # noqa: E402
    PetFusionBreakthroughService,
)
from tests.test_db_backend import db_backend  # noqa: E402


class PetFusionBreakthroughTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO player_pet_item VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0)",
                [
                    ("u", "main", "fox", 4, 100, 500, "old", 1),
                    ("u", "body", "fox", 1, 0, 0, "body-skill", 0),
                ],
            )
        self.service = PetFusionBreakthroughService(self.database)
        self.main = ("main", "fox", 4, 100, 500, "old", 1)
        self.materials = [("body", "fox", 1, 0, 0, "body-skill", 0)]

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
