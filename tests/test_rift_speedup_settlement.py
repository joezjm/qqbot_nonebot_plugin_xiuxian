import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot
from nonebot.exception import FinishedException

nonebot.init()

from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_speedup_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.rift.transaction_service import RiftSpeedupService
from tests.test_db_backend import db_backend


class RiftSpeedupSettlementTests(unittest.TestCase):


    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.db"
        self.rift = {"name": "test", "rank": 2, "time": 60}
        self.cd = {"type": 3, "create_time": "2026-07-14 10:00:00.000000", "scheduled_time": "60"}
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active',60)", (json.dumps(self.rift),))
            conn.execute("INSERT INTO user_cd VALUES('u',3,%s,'60')", (self.cd["create_time"],))
            conn.execute("INSERT INTO back VALUES('u',20012,1,1)")
            conn.execute("INSERT INTO back VALUES('u',20013,1,1)")
        self.service = RiftSpeedupService(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
