"""Exact indexed training ranks retain the live legacy rank contract."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.base.indexed_ranking import TRAINING_RANK_INDEXES
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.features.training import leaderboard_repository as leaderboard
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_exact_rank_indexes
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache


def _legacy_rank(uow, field, user_id, *, schema="main"):
    row = uow.query_one(
        "WITH ranked AS MATERIALIZED ("
        f'SELECT t.user_id,COALESCE(t."{field}",0) AS value FROM {schema}.training t '
        "WHERE t.user_id IS NOT NULL AND TRIM(CAST(t.user_id AS TEXT))<>'' "
        f"AND t.rowid=(SELECT MIN(c.rowid) FROM {schema}.training c WHERE c.user_id=t.user_id)), "
        "target AS (SELECT COALESCE((SELECT value FROM ranked WHERE user_id=?),0) AS value) "
        "SELECT target.value AS value,"
        "COALESCE(SUM(CASE WHEN xiuxian_int_cmp(ranked.value,0)>0 THEN 1 ELSE 0 END),0) AS total,"
        "COALESCE(SUM(CASE WHEN target.value>0 AND xiuxian_int_cmp(ranked.value,target.value)>0 "
        "THEN 1 ELSE 0 END),0) AS better FROM ranked CROSS JOIN target",
        (user_id,),
    ) or {}
    value = as_int_like(row.get("value"))
    return PersonalRank(
        int(row.get("better") or 0) + 1 if value > 0 else 0,
        int(row.get("total") or 0),
        value if value > 0 else 0,
    )


class TrainingIndexedRankingTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.game = Path(self.temp.name) / "game.db"
        self.player = Path(self.temp.name) / "player.db"
        self.huge = 10**100
        self.rows = [
            ("leader", str(self.huge + 10)),
            ("viewer", str(self.huge + 1).encode("ascii")),
            ("tie", str(self.huge + 1)),
            ("normal", "1e3"),
            ("decimal", "19.99"),
            ("real", 19.9),
            ("zero", 0),
            ("negative", "-2"),
            ("null", None),
            ("bad", "not-a-number"),
            ("nan", "NaN"),
            ("infinite", "Infinity"),
            ("bad_blob", b"\xff"),
            ("", str(self.huge + 500)),
            (" ", str(self.huge + 600)),
            (None, str(self.huge + 700)),
            (None, str(self.huge + 800)),
        ]
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("DELETE FROM training")
            uow.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?)",
                ((actor, actor) for actor, _ in self.rows if actor),
            )
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("DELETE FROM training")
            uow.executemany(
                "INSERT INTO training(user_id,points,completed) VALUES(?,?,?)",
                ((actor, value, value) for actor, value in self.rows),
            )
            apply_training_exact_rank_indexes(uow)
        self.repository = leaderboard.TrainingLeaderboardSqlRepository(self.game, self.player)


if __name__ == "__main__":
    unittest.main()
