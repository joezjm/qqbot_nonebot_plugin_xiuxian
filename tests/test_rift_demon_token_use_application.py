from __future__ import annotations

import asyncio
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nonebot
from nonebot.exception import FinishedException

from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.migrations import (
    apply_rift_demon_token_operations,
    apply_rift_demon_token_player_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class RiftDemonTokenUseApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="rift-demon-token-matcher-")
        root = Path(self.temp.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "boss", "rank": 4}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,500,100,80)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
            conn.execute("INSERT INTO back VALUES('u',20018,'token','item',1,'','',1)")
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("INSERT INTO rift VALUES('u',3)")
        with DatabaseUnitOfWork(self.game_db) as uow:
            apply_rift_demon_token_operations(uow)
        with DatabaseUnitOfWork(self.player_db) as uow:
            apply_rift_demon_token_player_schema(uow)
        self.application = RiftApplication(self.game_db, self.player_db)

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
