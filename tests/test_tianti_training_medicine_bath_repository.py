from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.tianti_training.repository import TiantiMedicineBathSqlRepository


class Profile:
    def default_data(self):
        return {
            "tianti_level": "one", "tianti_hp": 10, "last_settle_time": None,
            "medicine_last_time": None, "medicine_end_time": None,
            "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }

    def levels(self):
        return {"one": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 0}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in row.items() if value is not None})
        return data

    def cap(self, data):
        return 1000


class MedicineBathRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES ('u', 1, 5, 5)")
            conn.execute("SELECT 1")
        with mysql_client.connect(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tianti_info (user_id, tianti_level, tianti_hp, opened_qiaoxue, opened_qiaoxue_detail, qiaoxue_stage_opened) VALUES ('u', 'one', '10', '[]', '[]', '{}')")
        self.repo = TiantiMedicineBathSqlRepository(self.game, self.player, profile_reader=Profile())
        self.plan = ({"item_id": 1, "name": "herb", "amount": 2},)
        self.now = datetime(2026, 9, 14, 10)

    def tearDown(self):
        self.tmp.cleanup()

    def stocks(self):
        with mysql_client.connect(self.game) as conn:
            return conn.execute(
                "SELECT goods_num FROM back WHERE user_id='u' AND goods_id=1"
            ).fetchone()[0]


if __name__ == "__main__":
    unittest.main()
