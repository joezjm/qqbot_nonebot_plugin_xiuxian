import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.puppet.harvest_repository import HarvestReward, PuppetHarvestSqlRepository
from nonebot_plugin_xiuxian_2.features.puppet.migrations import apply_puppet_operations
from tests.test_db_backend import db_backend


class PuppetHarvestRepositoryTests(unittest.TestCase):
    """This fixture must mirror the real player schema: 灵田傀儡 IS the level."""

    def build(self, temp: str, *, puppet_level: int = 1, stone: int = 10_000_000, last: str = "2026-01-01 00:00:00"):
        game = Path(temp) / "game.db"
        player = Path(temp) / "player.db"
        with db_backend.transaction(game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES('u','化神境初期',%s,1,1)", (stone,))
            conn.execute(
                "SELECT 1"

            )
        with DatabaseUnitOfWork(game, immediate=True) as uow:
            apply_puppet_operations(uow)
        with db_backend.transaction(player) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                'INSERT INTO mix_elixir_info VALUES(\'u\',%s,0,1,0,%s)', (last, puppet_level)
            )
        return game, player

    @staticmethod
    def factory(level, quantity):
        return [(3001, "恒心草", "药材", quantity)]

    def harvest(self, repo, **kwargs):
        params = {
            "operation_id": "h1",
            "now": datetime(2026, 1, 2, 0, 0),
            "time_cost_hours": 23,
            "speed_base": 0.05,
            "harvest_costs": {1: 500},
            "harvest_bonus": 0,
            "reward_factory": self.factory,
        }
        params.update(kwargs)
        return repo.harvest("u", **params)


if __name__ == "__main__":
    unittest.main()
