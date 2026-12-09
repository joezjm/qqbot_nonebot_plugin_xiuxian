from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tianti_training.repository import TiantiQiaoxueSqlRepository


class _Profile:
    def default_data(self):
        return {"tianti_level": "one", "tianti_hp": 100, "last_settle_time": None, "medicine_last_time": None, "medicine_end_time": None, "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [], "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in row.items() if value is not None})
        data["opened_qiaoxue"] = [] if not data.get("opened_qiaoxue") else data["opened_qiaoxue"]
        data["opened_qiaoxue_detail"] = [] if not data.get("opened_qiaoxue_detail") else data["opened_qiaoxue_detail"]
        return data

    def levels(self):
        return {"one": {"rank": 1}}

    def qiaoxue_pool(self):
        return [{"name": "窍一", "group": "天罡", "effect_type": "base_per_min_ratio", "effect_value": 0.1}, {"name": "窍二", "group": "地煞", "effect_type": "hp_gain_pct", "effect_value": 0.2}]


class QiaoxueRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "player.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tianti_info (user_id, tianti_level, tianti_hp, opened_qiaoxue, opened_qiaoxue_detail) VALUES ('u', 'one', '100', '[]', '[]')")
            conn.execute("SELECT 1")
        self.repo = TiantiQiaoxueSqlRepository(self.database, profile_reader=_Profile())

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
