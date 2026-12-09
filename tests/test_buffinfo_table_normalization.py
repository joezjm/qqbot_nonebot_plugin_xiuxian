from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage
from tests.test_db_backend import db_backend


class BuffInfoTableNormalizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def normalize(self, conn) -> None:
        manager = object.__new__(XiuxianDateManage)
        manager.conn = conn
        manager._normalize_legacy_buffinfo_table(conn.cursor())


if __name__ == "__main__":
    unittest.main()
