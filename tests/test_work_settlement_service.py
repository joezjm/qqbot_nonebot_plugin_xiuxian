from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.work.transaction_service import WorkSettlementService
from nonebot_plugin_xiuxian_2.compatibility.legacy_work_settlement import (
    WorkSettlementService as LegacyWorkSettlementService,
)
from tests.test_db_backend import db_backend


class WorkSettlementServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 90))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_cd VALUES (%s,%s,%s,%s)", ("user", 2, "2026-07-13 01:00:00", "任务"))
            conn.execute("SELECT 1")
        self.service = WorkSettlementService(self.database)
        self.expected = {"create_time": "2026-07-13 01:00:00", "scheduled_time": "任务"}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def settle(self, operation_id="settle", **overrides):
        values = dict(exp_gain=20, item={"id": 1, "name": "奖励", "type": "特殊物品"}, max_exp=100, max_goods_num=99)
        values.update(overrides)
        return self.service.settle(operation_id, "user", self.expected, values["exp_gain"], values["item"], values["max_exp"], values["max_goods_num"])

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute("SELECT exp FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            work = conn.execute("SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id=%s", ("user",)).fetchone()
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 1)).fetchone()
        return int(user[0]), tuple(work), tuple(map(int, item)) if item else None


if __name__ == "__main__":
    unittest.main()
