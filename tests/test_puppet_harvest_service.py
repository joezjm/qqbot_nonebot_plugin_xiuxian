from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.puppet.transaction_service import (
    PuppetHarvestReward,
    PuppetHarvestService,
)
from tests.test_db_backend import db_backend


NOW = datetime(2026, 7, 11, 12, 0, 0)
LAST_HARVEST = "2026-07-10 12:00:00"


class PuppetHarvestServiceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "xiuxian.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s)",
                ("user-1", "化神境初期", 100, 1, 1),
            )
        with db_backend.transaction(self.player_database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO mix_elixir_info VALUES (%s, %s, %s, %s, %s, %s)",
                ("user-1", LAST_HARVEST, 2, 3, 0, 1),
            )
        self.service = PuppetHarvestService(
            self.game_database, self.player_database, max_goods_num=10
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, database: Path, sql: str, params=()):
        with db_backend.connection(database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None

    @staticmethod
    def rewards(level: str, quantity: int):
        return [PuppetHarvestReward(3001, "恒心草", "药材", quantity)]

    def harvest(self):
        return self.service.harvest(
            "user-1",
            now=NOW,
            time_cost_hours=23,
            speed_base=0.05,
            harvest_costs={1: 10},
            harvest_bonus=1,
            reward_factory=self.rewards,
        )


