from __future__ import annotations

import tempfile
import unittest
from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.alchemy_application import AlchemyApplication
from nonebot_plugin_xiuxian_2.features.back.migrations import apply_alchemy
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class AlchemyApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "alchemy.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 100))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s,NULL,NULL)", ("user", 1001, 5, 1, 4))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s,NULL,NULL)", ("user", 1002, 3, 0, 2))
        with DatabaseUnitOfWork(self.database) as uow:
            apply_alchemy(uow)
        self.application = AlchemyApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _state(self):
        with db_backend.connection(self.database) as conn:
            stone = conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0]
            items = conn.execute(
                "SELECT goods_id,goods_num,state,bind_num FROM back WHERE user_id=%s ORDER BY goods_id",
                ("user",),
            ).fetchall()
            operations = conn.execute("SELECT COUNT(*) FROM alchemy_operations").fetchone()[0]
        return int(stone), [tuple(map(int, row)) for row in items], int(operations)


if __name__ == "__main__":
    unittest.main()
