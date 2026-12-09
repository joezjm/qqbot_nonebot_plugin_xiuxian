from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetTravelClaimService
from tests.test_db_backend import db_backend


class PetTravelClaimServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        self.travel = {"pet_uid": "pet-1", "start_at": 1, "end_at": 2, "duration_hours": 1}
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("user", 100, 200))
            conn.execute(
                "SELECT 1"

            )
        with db_backend.transaction(self.player_database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet_item VALUES (%s,%s,%s)", ("user", "pet-1", 0))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet VALUES (%s, %s)", ("user", json.dumps(self.travel, ensure_ascii=False)))
        self.service = PetTravelClaimService(self.game_database, self.player_database)
        self.rewards = [{"id": 1, "name": "item", "type": "type", "amount": 2}]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def claim(self, operation_id="claim", **overrides):
        values = dict(travel=self.travel, stone=10, exp=20, items=self.rewards, max_goods=99)
        values.update(overrides)
        return self.service.claim(operation_id, "user", values["travel"], values["stone"], values["exp"], values["items"], values["max_goods"])

    def state(self):
        with db_backend.connection(self.game_database) as conn:
            user = conn.execute("SELECT stone, exp FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            item = conn.execute("SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 1)).fetchone()
        with db_backend.connection(self.player_database) as conn:
            travel = conn.execute("SELECT travel FROM player_pet WHERE user_id=%s", ("user",)).fetchone()[0]
        return tuple(map(int, user)), tuple(map(int, item)) if item else None, travel


if __name__ == "__main__":
    unittest.main()
