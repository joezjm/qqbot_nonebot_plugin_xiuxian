from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.illusion.choice_service import IllusionChoiceService
from nonebot_plugin_xiuxian_2.features.illusion.migrations import apply_illusion
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class IllusionChoiceServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", ("user", 100, 200))
            conn.execute("SELECT 1")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_illusion(uow)
        self.service = IllusionChoiceService(self.database)
        self.item = {"id": 1, "name": "item", "type": "type", "amount": 2}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def choose(self, operation_id="choice", **overrides):
        values = dict(period="2026-07-13", choice=1, stone=10, exp=20, item=self.item, max_goods=99)
        values.update(overrides)
        return self.service.choose(operation_id, "user", values["period"], 0, values["choice"], "option", values["stone"], values["exp"], values["item"], values["max_goods"])

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute("SELECT stone, exp FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            item = conn.execute("SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 1)).fetchone()
            choices = int(conn.execute("SELECT COUNT(*) FROM illusion_choices").fetchone()[0]) if conn.table_exists("illusion_choices") else 0
            stats = int(conn.execute("SELECT COALESCE(SUM(choice_count),0) FROM illusion_choice_stats").fetchone()[0]) if conn.table_exists("illusion_choice_stats") else 0
        return tuple(map(int, user)), tuple(map(int, item)) if item else None, choices, stats


if __name__ == "__main__":
    unittest.main()
