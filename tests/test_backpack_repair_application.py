from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.back.migrations import apply_backpack_repair
from nonebot_plugin_xiuxian_2.features.back.repair_application import BackpackRepairApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend
class BackpackRepairApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "repair.sqlite3"
        with db_backend.transaction(self.database) as conn:
            pass
            conn.execute("INSERT INTO user_xiuxian VALUES ('u1','甲')")
            conn.execute("INSERT INTO back VALUES ('u1',100,'旧名称',200,250,0,NULL)")
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
if __name__ == "__main__":
    unittest.main()