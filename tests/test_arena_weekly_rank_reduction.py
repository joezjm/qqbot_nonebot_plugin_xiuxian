from __future__ import annotations
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.arena.weekly_rank_application import (
    ArenaWeeklyRankApplication,
)
from nonebot_plugin_xiuxian_2.features.arena.migrations import (
    apply_arena_state,
    apply_arena_weekly_rank_reduction,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend
class ArenaWeeklyRankReductionTests(unittest.TestCase):
    business_week = "2026-W29"
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            apply_arena_state(uow)
            apply_arena_weekly_rank_reduction(uow)
        with db_backend.transaction(self.database) as conn:
            conn.executemany(
                "INSERT INTO arena(user_id,score,rank,win_streak) VALUES(%s,%s,%s,%s)",
                (
                    ("u1", 1100, "青铜", 2),
                    ("u2", 2000, "黄金", 3),
                    ("u3", 3300, "王者", 5),
                    ("u4", 1000, "青铜", 0),
                ),
            )
        self.service = ArenaWeeklyRankApplication(self.database)
        self.application = self.service
    def tearDown(self):
        self.temp.cleanup()
    @staticmethod
    def _migrate(uow):
        """The startup migrations own `arena` and the two reduction ledgers."""
        apply_arena_state(uow)
        apply_arena_weekly_rank_reduction(uow)
    def reduce(self, week=None, steps=2, chunk_size=500):
        return self.service.reduce(
            week or self.business_week,
            steps,
            chunk_size=chunk_size,
            updated_at="2026-07-17 20:00:00",
        )
    def reduce_with_application(self, week=None, steps=2, chunk_size=500):
        return self.application.reduce(
            week or self.business_week,
            steps,
            chunk_size=chunk_size,
            updated_at="2026-07-17 20:00:00",
        )
    def users(self):
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0]): (int(row[1]), str(row[2]), int(row[3]))
                for row in conn.execute(
                    "SELECT user_id,score,rank,win_streak FROM arena ORDER BY user_id"
                ).fetchall()
            }
    def targets(self):
        with db_backend.connection(self.database) as conn:
            return [
                tuple(row)
                for row in conn.execute(
                    "SELECT user_id,previous_score,previous_rank,previous_win_streak,"
                    "target_score,target_rank,status,error_text "
                    "FROM arena_weekly_rank_reduction_targets WHERE business_week=%s "
                    "ORDER BY ordinal",
                    (self.business_week,),
                ).fetchall()
            ]
if __name__ == "__main__":
    unittest.main()