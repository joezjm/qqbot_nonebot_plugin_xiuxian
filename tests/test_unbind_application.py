from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_unbind
from nonebot_plugin_xiuxian_2.features.back.unbind_application import UnbindApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class UnbindApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "unbind.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,NULL,NULL)", ("user", 20019, 3, 2))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,NULL,NULL)", ("user", 9001, 5, 4))
        with DatabaseUnitOfWork(self.database) as uow:
            apply_unbind(uow)
        self.application = UnbindApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _state(self):
        with db_backend.connection(self.database) as conn:
            rows = conn.execute(
                "SELECT goods_id,goods_num,bind_num FROM back ORDER BY goods_id"
            ).fetchall()
            count = conn.execute("SELECT COUNT(*) FROM unbind_item_operations").fetchone()[0]
        return [tuple(map(int, row)) for row in rows], int(count)


if __name__ == "__main__":
    unittest.main()
