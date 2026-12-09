from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.base.migrations import (
    apply_base_stone_robbery_operations,
    apply_base_stone_robbery_player_statistics,
)
from nonebot_plugin_xiuxian_2.features.base.robbery_repository import BaseStoneRobberySqlRepository
class BaseStoneRobberyRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            pass
            uow.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?)",
                (("robber", 100, 80, 20, 500, 200), ("victim", 120, 90, 30, 600, 1000)),
            )
            apply_base_stone_robbery_operations(uow)
        with DatabaseUnitOfWork(self.player, immediate=True) as uow:
            apply_base_stone_robbery_player_statistics(uow)
        self.repository = BaseStoneRobberySqlRepository(self.game, self.player)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    @staticmethod
    def _expected(hp, mp, stamina, exp, stone):
        return {"hp": hp, "mp": mp, "user_stamina": stamina, "exp": exp, "stone": stone}
    def _settle(self, operation_id="op", **changes):
        request = {
            "expected_robber": self._expected(100, 80, 20, 500, 200),
            "expected_victim": self._expected(120, 90, 30, 600, 1000),
            "robber_final": (70, 80),
            "victim_final": (1, 90),
            "winner_id": "robber",
            "battle_messages": ["robber wins"],
        }
        request.update(changes)
        return self.repository.settle(operation_id, "robber", "victim", **request)
    def _states(self):
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            return [
                tuple(row.values())
                for row in uow.query_all(
                    "SELECT user_id,hp,mp,user_stamina,exp,stone FROM user_xiuxian "
                    "WHERE user_id IN ('robber','victim') ORDER BY user_id"
                )
            ]
if __name__ == "__main__":
    unittest.main()