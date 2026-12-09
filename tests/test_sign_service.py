from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_sign_in import SignInService
from tests.test_db_backend import db_backend


class SignInServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sign.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("u1", 0, 100))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("u2", 1, 200))
        self.service = SignInService(self.database, randint=lambda lower, upper: 25)
        with db_backend.transaction(self.database) as conn:
            self.service._ensure_operations(conn)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
