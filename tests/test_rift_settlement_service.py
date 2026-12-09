from __future__ import annotations

import json
import tempfile
import unittest
import asyncio
import importlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot
from nonebot.exception import FinishedException

nonebot.init()

from nonebot_plugin_xiuxian_2.features.rift.transaction_service import (
    RiftSettlementService,
)
from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_settlement_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class RiftSettlementServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_db = root / "game.db"
        self.player_db = root / "player.db"
        self.rift = {"name": "test", "rank": 2, "time": 30}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100,200,80,60)")
            conn.execute(
                "INSERT INTO user_cd VALUES('u',3,'2000-01-01 00:00:00','30')"
            )
            conn.execute(
                "INSERT INTO rift_entries VALUES('u',%s,'active')",
                (json.dumps(self.rift),),
            )
        with db_backend.transaction(self.player_db) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO rift VALUES('u',7)")
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO statistics VALUES('u',2)")
        self.service = RiftSettlementService(self.game_db, self.player_db)
        self.user = {"stone": 100, "exp": 200, "hp": 80, "mp": 60}
        self.outcome = {
            "delta": {"stone": 15, "exp": 20, "hp": -10},
            "items": [
                {
                    "id": 300,
                    "name": "loot",
                    "type": "weapon",
                    "amount": 1,
                }
            ],
            "statistics": {"秘境次数": 1},
            "message": "fixed event\ncurrent progress: 8/10",
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def settle(self, operation_id="op", **changes):
        values = {
            "user_id": "u",
            "expected_rift": self.rift,
            "expected_user": self.user,
            "expected_explore_count": 7,
            "outcome": self.outcome,
            "max_goods_num": 1000,
        }
        values.update(changes)
        return self.service.settle(operation_id=operation_id, **values)


if __name__ == "__main__":
    unittest.main()
