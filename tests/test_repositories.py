from __future__ import annotations

import ast
import importlib.util
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.features.economy_ledger.migrations import (
    apply_economy_operations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "nonebot_plugin_xiuxian_2"
    / "infrastructure" / "database" / "game_repositories.py"
)
SPEC = importlib.util.spec_from_file_location("xiuxian_repositories", MODULE_PATH)
if SPEC is None or SPEC.loader is None:  # pragma: no cover
    raise RuntimeError(f"Unable to load {MODULE_PATH}")
repositories = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repositories)


class RepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "repository.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)",
                ("1001", "测试道友", 100, 50),
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)",
                ("1002", "另一位道友", 20, 10),
            )
            conn.execute("ALTER TABLE user_xiuxian ADD COLUMN level TEXT")
            conn.execute(
                "UPDATE user_xiuxian SET level=%s WHERE user_id=%s",
                ("筑基", "1001"),
            )
            conn.execute(
                "UPDATE user_xiuxian SET level=%s WHERE user_id=%s",
                ("练气", "1002"),
            )
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            apply_economy_operations(uow)
        self.logs: list[dict] = []

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @contextmanager
    def connection(self):
        conn = db_backend.connect(self.database)
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def read_query(self, sql, params=None, *, one=False, dict_row=False, **_):
        with db_backend.connection(self.database) as conn:
            cur = conn.execute(sql, params or ())
            row = cur.fetchone() if one else cur.fetchall()
            if not dict_row or row is None:
                return row
            columns = [column[0] for column in cur.description]
            if one:
                return dict(zip(columns, row))
            return [dict(zip(columns, item)) for item in row]

    def log_change(self, context, **payload):
        self.logs.append({"context": context, **payload})


if __name__ == "__main__":
    unittest.main()
