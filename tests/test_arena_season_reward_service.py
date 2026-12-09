from __future__ import annotations
import asyncio
import tempfile
import unittest
from tests import mysql_client
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.arena.season_reward_application import (
    ArenaSeasonRewardApplication,
)
from nonebot_plugin_xiuxian_2.features.arena.migrations import (
    apply_arena_season_reward,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.features.arena.season_reward_repository import ArenaSeasonRewardRepository
from nonebot_plugin_xiuxian_2.features.arena.season_reward_application import ArenaSeasonRewardResetError
class ArenaSeasonRewardServiceTests(unittest.TestCase):
    reset = {"daily_challenges_used": 3, "daily_extra_challenges": 1, "daily_challenge_buys": 1, "last_reset_date": "old", "last_buy_date": "old"}
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s)", ("user",))
        with db_backend.transaction(self.player) as conn:
            conn.execute("INSERT INTO arena VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", ("user", 2000, "黄金", 10, 20, 3, 1, 1, "old", "old"))
        with DatabaseUnitOfWork(self.game) as uow:
            apply_arena_season_reward(uow)
        self.service = ArenaSeasonRewardApplication(self.game, self.player)
    def tearDown(self):
        self.temp.cleanup()
    def claim(self, operation="reward", **overrides):
        values = dict(score=2000, rank="黄金", position=1, honor=10, total=20, reset=self.reset)
        values.update(overrides)
        return self.service.claim(operation, "user", "2026-07-13", values["score"], values["rank"], values["position"], values["honor"], values["total"], 300, 500, [{"id": 1, "name": "item", "type": "type", "amount": 2}], 99, expected_reset=values["reset"])
    def state(self):
        with db_backend.connection(self.player) as conn:
            arena = conn.execute("SELECT honor_points,total_honor_earned,daily_challenges_used,daily_extra_challenges,daily_challenge_buys,last_reset_date,last_buy_date FROM arena WHERE user_id=%s", ("user",)).fetchone()
        with db_backend.connection(self.game) as conn:
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 1)).fetchone()
        return tuple(arena), tuple(item) if item else None
    def legacy_text(self):
        with db_backend.transaction(self.player) as conn:
            conn.execute("DROP TRIGGER rewrite_reward_honor")
            conn.execute("INSERT INTO arena VALUES('user','2e3','黄金','1e1','2e1',3,1,1,'old','old')")
            conn.execute("INSERT INTO arena VALUES('lower','900','黄金','0','0',0,0,0,'old','old')")
    def snapshot(self):
        result = []
        for path in (self.game, self.player):
            with mysql_client.connect(path) as conn:
                result.append(list(conn.iterdump()))
        return result
if __name__ == "__main__":
    unittest.main()