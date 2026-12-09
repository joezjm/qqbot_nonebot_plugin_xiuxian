import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectMembershipService
from tests.test_db_backend import db_backend


class SectTaskRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "sect.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", ("u",1,0))
            conn.execute("INSERT INTO sects VALUES (%s)", (1,))
            conn.execute("INSERT INTO sect_task_state VALUES (%s,%s,%s,%s,%s,%s,0,1,'','',NULL)", ("u",1,"旧任务",'{"type": 1}',"2026-07-13","accepted"))
        self.service = SectMembershipService(self.db)

    def tearDown(self): self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.db) as conn:
            return tuple(conn.execute("SELECT task_key,task_data,status FROM sect_task_state WHERE user_id=%s", ("u",)).fetchone())


if __name__ == '__main__': unittest.main()
