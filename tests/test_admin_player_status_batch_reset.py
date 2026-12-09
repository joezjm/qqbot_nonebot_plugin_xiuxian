from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminPlayerStatusBatchResetService,
)
from tests.test_db_backend import db_backend


class AdminPlayerStatusBatchResetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s,%s)",
                (
                    ("1", 100, 1, 2, 3, 4),
                    ("2", 201, 5, 6, 7, 8),
                    ("3", 300, 9, 10, 11, 12),
                ),
            )
        self.service = AdminPlayerStatusBatchResetService(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self, user_id):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(
                "SELECT exp,hp,mp,atk,user_stamina FROM user_xiuxian "
                "WHERE user_id=%s",
                (str(user_id),),
            ).fetchone()
            return tuple(row) if row else None

    def reset(self, operation="batch", user_ids=("1", "2"), **changes):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_ids=user_ids,
            max_stamina=20,
            chunk_size=100,
        )
        values.update(changes)
        return self.service.reset(**values)


if __name__ == "__main__":
    unittest.main()
