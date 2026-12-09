import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.manual_disband_repository import SectManualDisbandSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_manual_disband
from tests.test_db_backend import db_backend


class SectManualDisbandRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO sects VALUES(1,'青云','owner')")
            conn.execute("INSERT INTO user_xiuxian VALUES('owner',1,0,100)")
            conn.execute("INSERT INTO user_xiuxian VALUES('elder',1,2,80)")
            conn.execute("INSERT INTO user_xiuxian VALUES('outsider',NULL,NULL,30)")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_sect_manual_disband(uow)
        self.repository = SectManualDisbandSqlRepository(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def row(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()


