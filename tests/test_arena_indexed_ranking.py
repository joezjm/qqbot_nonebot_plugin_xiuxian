"""Live arena index reads retain the legacy sort and personal-rank rules."""
from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_exact_rank_indexes
from nonebot_plugin_xiuxian_2.features.arena.state_repository import ArenaStateRepository
from nonebot_plugin_xiuxian_2.features.base.indexed_ranking import (
    ARENA_SCORE_ORDER_INDEX,
    ARENA_SCORE_RANK_INDEX,
    rank_index_available,
)
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


LEGACY_TOP = (
    "SELECT user_id,COALESCE(score,0) AS score FROM arena "
    "ORDER BY xiuxian_int_text(COALESCE(score,0)) COLLATE xiuxian_integer DESC LIMIT ?"
)
LEGACY_RANK = (
    "WITH target AS ("
    "SELECT EXISTS(SELECT 1 FROM arena WHERE user_id=?) AS present,"
    "COALESCE((SELECT score FROM arena WHERE user_id=? ORDER BY rowid ASC LIMIT 1),0) AS value"
    ") SELECT target.value AS value,"
    "COUNT(CASE WHEN xiuxian_int_cmp(COALESCE(arena.score,0),0)>0 THEN 1 END) AS total,"
    "COUNT(CASE WHEN target.present=1 AND "
    "xiuxian_int_cmp(COALESCE(arena.score,0),target.value)>0 THEN 1 END) AS better "
    "FROM target LEFT JOIN arena ON 1=1 GROUP BY target.present,target.value"
)


class ArenaIndexedRankingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "player.db"
        with DatabaseUnitOfWork(self.database) as uow:
            # Legacy databases can retain duplicate IDs and untyped scores.
            pass
        self.repository = ArenaStateRepository(self.database)

    def _seed(self, rows):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.executemany("INSERT INTO arena(user_id,score) VALUES(?,?)", rows)

    def _migrate(self):
        with DatabaseUnitOfWork(self.database) as uow:
            apply_arena_exact_rank_indexes(uow)

    def _legacy_top(self, limit):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(LEGACY_TOP, (max(0, int(limit)),))
        return tuple((str(row["user_id"]), as_int_like(row["score"])) for row in rows)

    def _legacy_rank(self, user_id):
        user_id = str(user_id).strip()
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = uow.query_one(LEGACY_RANK, (user_id, user_id)) or {}
        value = max(0, as_int_like(row.get("value")))
        return PersonalRank(
            int(row.get("better") or 0) + 1 if value > 0 else 0,
            int(row.get("total") or 0), value,
        )

    def _numeric_rows(self):
        return (
            ("leader", b"100000000000000000000000000000000007"),
            ("tie-a", "1e3"), ("tie-b", 1000), ("viewer", 900.9),
            ("duplicate", 200), ("duplicate", 5000),
            ("negative", -5), ("zero", 0), ("null", None),
            ("invalid", "not-an-integer"), ("invalid-bytes", b"\xff"),
            ("control-positive", "\x1c3000"), ("decimal", "9e2"),
            ("infinity", "Infinity"), ("negative-huge", b"-9999999999999999999999999"),
            (None, 1000), (b"bytes", 1000), ("None", 998),
            (" spaced ", 997), ("b'bytes'", 996),
        )


if __name__ == "__main__":
    unittest.main()
