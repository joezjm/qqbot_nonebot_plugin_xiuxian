from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.buff.pvp_repository import NormalPvpSqlRepository


class NormalPvpRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as connection:
            connection.execute(
                "SELECT 1"
            )
            connection.execute(
                "SELECT 1"
            )
            connection.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?)",
                [("challenger", 100, 80, 3, 500), ("opponent", 120, 90, 4, 600)],
            )
        with mysql_client.connect(self.player) as connection:
            connection.execute(
                "SELECT 1"
            )
        self.repository = NormalPvpSqlRepository(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _settle(self, operation_id: str = "pvp-op", **changes):
        request = {
            "expected_challenger_hp": 100,
            "expected_challenger_mp": 80,
            "expected_challenger_stamina": 3,
            "expected_challenger_exp": 500,
            "expected_opponent_hp": 120,
            "expected_opponent_mp": 90,
            "expected_opponent_stamina": 4,
            "expected_opponent_exp": 600,
            "challenger_final_hp": 55,
            "challenger_final_mp": 30,
            "opponent_final_hp": 70,
            "opponent_final_mp": 40,
            "winner_id": "challenger",
            "winner_name": "challenger-name",
            "battle_messages": ["battle finished"],
        }
        request.update(changes)
        return self.repository.settle(operation_id, "challenger", "opponent", **request)


if __name__ == "__main__":
    unittest.main()
