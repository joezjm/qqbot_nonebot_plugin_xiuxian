from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_weekly, apply_sect_weekly_player
from nonebot_plugin_xiuxian_2.features.sect.weekly_reward_repository import SectWeeklyRewardSqlRepository


class _Clock:
    def now(self):
        return datetime(2026, 7, 20, 12, 30, 0)


class SectWeeklyRewardRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.execute("INSERT INTO user_xiuxian VALUES('u',1,10,20,30)")
            uow.execute("DELETE FROM sects WHERE sect_id=1")
            uow.execute("INSERT INTO sects VALUES(1,100,200)")
            uow.execute(
                "SELECT 1"
            )
            uow.execute(
                "SELECT 1"
            )
            uow.executemany(
                "INSERT INTO sect_weekly_goal VALUES(1,'2026-W29',?,?,?,'{}','')",
                (("g1", 10, 10), ("g2", 20, 20), ("pending", 1, 5)),
            )
            apply_sect_weekly(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("DELETE FROM sects WHERE sect_id=1")
            uow.execute("INSERT INTO boss_limit VALUES('u')")
            apply_sect_weekly_player(uow)
        self.repository = SectWeeklyRewardSqlRepository(self.game, self.player, clock=_Clock())
        self.goals = [
            {
                "key": "g1",
                "name": "目标一",
                "target": 10,
                "rewards": {
                    "stone": 5,
                    "exp": 6,
                    "sect_contribution": 7,
                    "sect_scale": 8,
                    "sect_materials": 9,
                    "boss_integral": 10,
                    "items": [{"id": 101, "name": "周常令", "type": "道具", "amount": 2}],
                },
            },
            {
                "key": "g2",
                "name": "目标二",
                "target": 20,
                "rewards": {
                    "stone": 11,
                    "sect_contribution": 12,
                    "sect_scale": 13,
                    "sect_materials": 14,
                    "boss_integral": 15,
                    "items": [{"id": 101, "name": "周常令", "type": "道具", "amount": 3}],
                },
            },
        ]


    def tearDown(self):
        self.tmp.cleanup()

    def claim(self, operation_id="op", **changes):
        args = dict(
            operation_id=operation_id,
            user_id="u",
            sect_id=1,
            week_key="2026-W29",
            goals=self.goals,
            max_goods_num=100,
        )
        args.update(changes)
        return self.repository.claim(**args)


if __name__ == "__main__":
    unittest.main()
