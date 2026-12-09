from __future__ import annotations

from tests import mysql_client
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.base import season_rank_service as ranks
from nonebot_plugin_xiuxian_2.infrastructure.filesystem.json_store import safe_json_loads
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from tests.test_db_backend import db_backend


class SeasonRankLiveBatchTests(unittest.TestCase):
    now = date(2026, 11, 28)

    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("CREATE INDEX rank_subject ON season_rank(rank_key,user_id)")
            conn.execute("DROP TABLE season_rank")
        self.connection = db_backend.connect(self.database)
        self.addCleanup(self.connection.close)
        self.calls = []
        self.manager = SimpleNamespace(
            database_path=self.database,
            conn=self.connection,
            lock=threading.RLock(),
            _read_query=self._read,
        )
        manager_patch = patch.object(ranks, "_sql_message", return_value=self.manager)
        manager_patch.start()
        self.addCleanup(manager_patch.stop)

    def _query(self, sql, params=(), *, one=False, dict_row=False):
        cursor = self.connection.execute(sql, params)
        columns = [column[0] for column in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return (rows[0] if rows else None) if one else rows

    def _read(self, sql, params=(), *, one=False, dict_row=False):
        self.calls.append((sql, params))
        return self._query(sql, params, one=one, dict_row=dict_row)

    def _insert(
        self, rank_type, score, *, mode="monthly", user_id="player", sect_id=0,
        updated_at="b", extra='{"source":"fixture"}',
    ):
        rank_key, normalized, period = ranks._build_rank_identity(rank_type, mode, self.now)
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO season_rank VALUES(?,?,?,?,?,?,?,?,?)",
                (rank_key, normalized, period, rank_type, user_id, sect_id, score, extra, updated_at),
            )
        return rank_key

    def _reference(self, user_id, rank_type, mode="monthly"):
        # Independent legacy two-query oracle, including its target coercion.
        rank_key = ranks._build_rank_identity(rank_type, mode, self.now)[0]
        row = self._query(
            "SELECT r.rank_key,r.mode,r.period_key,r.rank_type,r.user_id,r.sect_id,"
            "r.score,r.extra,r.updated_at,COALESCE(u.user_name,r.user_id) AS user_name "
            "FROM season_rank AS r LEFT JOIN user_xiuxian AS u "
            "ON u.user_id=r.user_id AND r.user_id<>'' "
            "WHERE r.rank_key=? AND r.user_id=? "
            "ORDER BY xiuxian_int_text(r.score) COLLATE xiuxian_integer DESC,"
            "r.updated_at ASC LIMIT 1",
            (rank_key, str(user_id)), one=True,
        )
        if row is None:
            return None
        position = self._query(
            "SELECT COUNT(1)+1 AS rank_value FROM season_rank "
            "WHERE rank_key=? AND xiuxian_int_cmp(score,?)>0",
            (rank_key, as_int_like(row["score"])), one=True,
        )
        row["rank"] = position["rank_value"]
        row["score"] = as_int_like(row["score"])
        row["extra_data"] = safe_json_loads(row["extra"], {})
        return row


if __name__ == "__main__":
    unittest.main()
