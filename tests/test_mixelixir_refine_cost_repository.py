from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_refine_claim
from nonebot_plugin_xiuxian_2.features.mixelixir.refine_cost_repository import MixelixirRefineCostSqlRepository
from tests.test_db_backend import db_backend


class MixelixirRefineCostRepositoryTests(unittest.TestCase):
    def _database(self, temp: str) -> Path:
        db = Path(temp) / "game.db"
        with db_backend.transaction(db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1)")
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO back VALUES('u',1,'草','药材',3,0)")
            conn.execute("INSERT INTO back VALUES('u',2,'炉','炼丹炉',1,0)")
        with DatabaseUnitOfWork(db) as uow:
            apply_mixelixir_refine_claim(uow)
        return db

    def _start(self, repo, operation_id="r1", materials=None):
        return repo.start(
            operation_id,
            "u",
            "custom",
            1,
            {"丹药控火": "1", "炼丹记录": {}, "炼丹经验": "10"},
            {"丹药控火": "1", "炼丹记录": {"20": {"name": "丹", "num": 1}}, "炼丹经验": "15"},
            99,
            recipe_key="custom:草2",
            materials=materials or {1: 2},
            furnace_id=2,
            reward_id=20,
            reward_name="丹",
            reward_quantity=1,
        )


if __name__ == "__main__":
    unittest.main()
