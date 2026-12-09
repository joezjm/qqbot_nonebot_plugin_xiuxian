from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import InfiltrateFailureService
from tests.test_db_backend import db_backend


class InfiltrateFailureServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("u", 1000))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("u", 1, "", 0, 0, "", 0, 0))
            conn.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("t", 1, "", 0, 0, "", 0, 1))
        self.service = InfiltrateFailureService(self.game, self.player)

    def tearDown(self):
        self.temp_dir.cleanup()

    def settle(self, operation_id="op", **overrides):
        values = dict(day="2026-07-13", field="infiltrate_active_count", loss=200, guard=True)
        values.update(overrides)
        return self.service.settle(operation_id, "u", "t", values["day"], values["field"], 3, 3, values["loss"], values["guard"])

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("u",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            visitor = tuple(conn.execute("SELECT infiltrate_date,infiltrate_active_count FROM dongfu_status WHERE user_id=%s", ("u",)).fetchone())
            target = tuple(conn.execute("SELECT intrude_date,intrude_count,patrol_guard FROM dongfu_status WHERE user_id=%s", ("t",)).fetchone())
        return stone, visitor, target


if __name__ == "__main__":
    unittest.main()
