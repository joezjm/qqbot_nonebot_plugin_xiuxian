from __future__ import annotations

import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import (
    _create_numeric_rank_generation,
    run_core_migrations,
)
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage


def _is_rank_computation(sql):
    return "COUNT(DISTINCT" in sql or sql.startswith("WITH RECURSIVE numeric_rank_keys")


class CoreRankIndexTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "game.db"

        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO user_xiuxian(user_id, exp, stone) VALUES(%s, %s, %s)",
                (
                    ("leader", "100000000000000000002", "900"),
                    ("tie-a", "1e3", "100000000000000000001"),
                    ("tie-b", "1000", "100000000000000000001"),
                    ("viewer", "900", "1e3"),
                    ("legacy-invalid", "not-an-integer", "not-an-integer"),
                ),
            )

    def _plan(self, sql: str, user_id: str):
        with db_backend.connection(self.database) as conn:
            return [
                str(row[3])
                for row in conn.execute("EXPLAIN QUERY PLAN " + sql, (user_id,)).fetchall()
            ]


if __name__ == "__main__":
    unittest.main()
