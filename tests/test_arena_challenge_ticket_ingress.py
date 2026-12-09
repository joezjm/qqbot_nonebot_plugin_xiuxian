from __future__ import annotations

import asyncio
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot
from nonebot.exception import FinishedException

nonebot.init()

from nonebot_plugin_xiuxian_2.features.arena.application import ArenaApplication
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_challenge_ticket, apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from tests.test_db_backend import db_backend


class ArenaChallengeTicketIngressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("INSERT INTO back VALUES('u',20024,'竞技场挑战券','特殊道具',3,'','',3)")
            apply_arena_challenge_ticket(uow)
            OperationLedger().ensure_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_arena_state(uow)
            uow.execute("INSERT INTO arena(user_id,daily_challenges_used,daily_extra_challenges) VALUES('u',2,1)")

    def tearDown(self):
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
