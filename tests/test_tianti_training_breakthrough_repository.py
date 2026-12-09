from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tianti_training.repository import TiantiBreakthroughSqlRepository


class _Profile:
    def default_data(self):
        return {"tianti_level": "one", "tianti_hp": 0, "last_settle_time": None, "medicine_last_time": None, "medicine_end_time": None, "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [], "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {}}

    def clean(self, row):
        data = self.default_data()
        data.update({k: v for k, v in row.items() if v is not None})
        return data

    def next_level(self, level):
        return ("two", {"need_hp": 80, "min_xx_level": "rank"}) if level == "one" else (None, {})

    def cultivation_rank(self, level):
        return 2


class BreakthroughRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "player.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tianti_info (user_id, tianti_level, tianti_hp) VALUES ('u', 'one', '100')")
            conn.execute("SELECT 1")
        self.repo = TiantiBreakthroughSqlRepository(self.database, profile_reader=_Profile())

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
