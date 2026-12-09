from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tianti_settlement.repository import TiantiSettlementSqlRepository


class Profile:
    def default_data(self):
        return {"tianti_level": "one", "tianti_hp": 10, "last_settle_time": None, "medicine_last_time": None, "medicine_end_time": None, "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [], "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {}}

    def levels(self):
        return {"one": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 0}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in row.items() if value is not None})
        return data

    def cap(self, data):
        return 1000


class SettlementRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "player.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tianti_info (user_id, tianti_level, tianti_hp, last_settle_time, opened_qiaoxue, opened_qiaoxue_detail, qiaoxue_stage_opened) VALUES ('u', 'one', '10', '2026-09-14 09:00:00', '[]', '[]', '{}')")
            conn.execute("SELECT 1")
        self.repo = TiantiSettlementSqlRepository(self.database, profile_reader=Profile())

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
