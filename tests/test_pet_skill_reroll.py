from __future__ import annotations

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import (  # noqa: E402
    PetSkillRerollService,
)
from tests.test_db_backend import db_backend  # noqa: E402


class PetSkillRerollTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES ('u',20032,1)")
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO player_pet_item VALUES ('u','pet','fox',5,2,50,'old',1,0)")
        self.service = PetSkillRerollService(self.game, self.player)
        self.snapshot = ("pet", "fox", 5, 2, 50, "old", 1)

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
