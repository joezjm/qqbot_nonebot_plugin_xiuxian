from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from tests import mysql_client
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.core.numeric import (
    register_numeric_functions,
    sqlite_int_sort_key,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import (
    _migration_20261126_0002_independent_numeric_rank_generation,
)
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage


class _RecordedConnection:
    def __init__(self, connection):
        self.connection = connection
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return self.connection.execute(sql, params)

    def rollback(self):
        self.connection.rollback()

    def count_queries(self):
        return [sql for sql, _ in self.calls if "COUNT(DISTINCT" in sql.upper()]

    def recursive_queries(self):
        return [sql for sql, _ in self.calls if sql.lstrip().upper().startswith("WITH RECURSIVE")]

    def plan_queries(self):
        return [sql for sql, _ in self.calls if sql.startswith("EXPLAIN QUERY PLAN ")]

    def schema_queries(self):
        return [sql for sql, _ in self.calls if sql == "PRAGMA schema_version"]

    def schema_refresh_queries(self):
        return [sql for sql, _ in self.calls if sql == "SELECT 1 FROM sqlite_master LIMIT 1"]


class ExactRankSeekTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "ranks.db"
        with mysql_client.connect(self.database) as connection:
            register_numeric_functions(connection)
            connection.execute(
                "SELECT 1"
            )
            for column in ("exp", "stone"):
                connection.execute(
                    f'CREATE INDEX idx_user_xiuxian_{column}_rank_key_v2 '
                    f'ON user_xiuxian(xiuxian_int_sort_key_compact("{column}"))'
                )

    def _replace(self, values):
        with mysql_client.connect(self.database) as connection:
            register_numeric_functions(connection)
            connection.execute("DELETE FROM user_xiuxian")
            connection.executemany(
                "INSERT INTO user_xiuxian(user_id,exp,stone) VALUES(?,?,?)",
                [(str(index), value, value) for index, value in enumerate(values)],
            )

    @contextmanager
    def _connection(self):
        connection = db_backend.connect_readonly(self.database)
        try:
            connection.execute("PRAGMA busy_timeout=0")
            connection.execute("BEGIN")
            yield _RecordedConnection(connection)
        finally:
            connection.rollback()
            connection.close()

    def _rank(self, connection, value, *, column="exp", ceiling=None, plan_context=None):
        return XiuxianDateManage._read_numeric_rank_for_value(
            SimpleNamespace(), column, sqlite_int_sort_key(value),
            connection=connection, ceiling=ceiling, plan_context=plan_context,
        )


if __name__ == "__main__":
    unittest.main()
