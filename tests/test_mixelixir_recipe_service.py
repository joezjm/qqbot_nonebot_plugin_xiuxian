from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import MixelixirRecipeService
from tests.test_db_backend import db_backend


class RecipeServiceTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "game.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("u", 1))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s)", ("u", 1, "草", "药材", 3))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s)", ("u", 2, "炉", "炼丹炉", 1))
        self.service = MixelixirRecipeService(self.db)
        self.materials = [{"id": 1, "name": "草", "quantity": 3}]
        self.furnaces = [{"id": 2, "name": "炉", "quantity": 1}]
        self.recipes = [{"recipe_key": "r", "materials": [{"id": 1, "quantity": 2}], "furnace": {"id": 2}, "reward_id": 3, "reward_name": "丹"}]

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, op="op", recipes=None):
        return self.service.save(op, "u", 1, self.materials, self.furnaces, recipes or self.recipes)


if __name__ == "__main__":
    unittest.main()
