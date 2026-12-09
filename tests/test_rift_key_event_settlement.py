import asyncio
import importlib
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
from nonebot_plugin_xiuxian_2.features.rift.migrations import (
    apply_rift_demon_token_player_schema,
    apply_rift_key_event_operations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.rift.transaction_service import RiftKeyEventSettlementService
from nonebot_plugin_xiuxian_2.features.rift.key_event_repository import RiftKeyEventResult
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import result_failure
from tests.test_db_backend import db_backend


class RiftKeyEventSettlementTests(unittest.TestCase):


    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "test", "rank": 2, "time": 30}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100,200,80,60)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
            conn.execute("INSERT INTO back VALUES('u',20001,'key','item',1,'','',1)")
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO rift VALUES('u',9)")
        self.service = RiftKeyEventSettlementService(self.game_db, self.player_db)
        self.user = {"stone": 100, "exp": 200, "hp": 80, "mp": 60}
        self.outcome = {"delta": {"stone": 15, "hp": -20}, "items": [{"id": 300, "name": "loot", "type": "weapon", "amount": 1}], "progress_reward": {"id": 20018, "name": "token", "type": "item", "amount": 1}, "statistics": {"rift_combat": 1}, "message": "fixed"}

    def tearDown(self):
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
