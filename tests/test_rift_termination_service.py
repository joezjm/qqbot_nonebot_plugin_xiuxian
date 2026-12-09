import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.rift.transaction_service import RiftTerminationService
from tests.test_db_backend import db_backend


class RiftTerminationServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.db"
        self.snapshot = {"name": "test", "rank": 2, "time": 30}
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_cd VALUES ('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES ('u',%s,'active')", ('{"name":"test","rank":2,"time":30}',))
        self.service = RiftTerminationService(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
