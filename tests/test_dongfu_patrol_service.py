from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import DongfuPatrolService
from tests.test_db_backend import db_backend


class DongfuPatrolServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", ("u", 16, 100))
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s,%s,%s)", ("u", 1, "", 0, 0))
        self.service = DongfuPatrolService(self.game, self.player)

    def tearDown(self): self.temp_dir.cleanup()

    def patrol(self, operation_id="op", **overrides):
        values = dict(day="2026-07-13", stamina=8, limit=3, stone=50000, reward=(21005, "灵息露", 1), maximum=99)
        values.update(overrides)
        return self.service.patrol(operation_id, "u", values["day"], values["stamina"], values["limit"], values["stone"], values["reward"], values["maximum"])

    def state(self):
        with db_backend.connection(self.game) as conn:
            user = conn.execute("SELECT user_stamina,stone FROM user_xiuxian WHERE user_id=%s", ("u",)).fetchone()
            item = conn.execute("SELECT goods_num FROM back WHERE user_id=%s AND goods_id=%s", ("u", 21005)).fetchone()
        with db_backend.connection(self.player) as conn:
            patrol = conn.execute("SELECT patrol_date,patrol_count,patrol_guard FROM dongfu_status WHERE user_id=%s", ("u",)).fetchone()
        return tuple(map(int, user)), tuple(patrol), int(item[0]) if item else 0


