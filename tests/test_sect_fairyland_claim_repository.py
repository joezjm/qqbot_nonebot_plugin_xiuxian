import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.clock import SystemClock
from nonebot_plugin_xiuxian_2.features.sect_fairyland.claim_repository import SectFairylandSqlRepository
from nonebot_plugin_xiuxian_2.features.sect_fairyland.migrations import apply_sect_fairyland_player
from nonebot_plugin_xiuxian_2.features.tianti_training.migrations import apply_tianti_player_info


class _Clock:
    def now(self):
        return datetime(2026, 9, 27, 10, 0, 0)


class _Profile:
    fields = {
        "tianti_level": "初境", "tianti_hp": 0, "last_settle_time": None,
        "medicine_last_time": None, "medicine_end_time": None,
        "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
        "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
    }

    def default_data(self):
        return dict(self.fields)

    def levels(self):
        return {"初境": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 1000}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in (row or {}).items() if value is not None})
        data["tianti_hp"] = int(data["tianti_hp"] or 0)
        return data

    def cap(self, _data):
        return 10000


class SectFairylandDefaultProfilePathTests(unittest.TestCase):
    def test_default_profile_reader_resolves_data_beside_player_database(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        data = Path(temp.name)
        (data / "炼体").mkdir()
        (data / "炼体" / "炼体境界.json").write_text(
            json.dumps({"初境": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 1000}}),
            encoding="utf-8",
        )
        repository = SectFairylandSqlRepository(data / "player.sqlite3")
        self.assertEqual(repository.profile.path, data / "炼体" / "炼体境界.json")
        self.assertEqual(repository.profile.default_data()["tianti_level"], "初境")


class SectFairylandSqlRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.player = Path(self.temp.name) / "player.sqlite3"
        with DatabaseUnitOfWork(self.player) as uow:
            apply_tianti_player_info(uow)
            apply_sect_fairyland_player(uow)
            uow.execute(
                "INSERT INTO tianti_info(user_id,tianti_level,tianti_hp,medicine_end_time,"
                "medicine_effect,medicine_name,opened_qiaoxue_detail) VALUES(?,?,?,?,?,?,?)",
                (
                    "user", "初境", "10", "2026-09-27 11:00:00", "2.0", "灵泉浴",
                    json.dumps([
                        {"effect_type": "base_per_min_ratio", "effect_value": 0.5},
                        {"effect_type": "hp_gain_pct", "effect_value": 0.2},
                    ]),
                ),
            )
        self.repository = SectFairylandSqlRepository(
            self.player,
            profile_reader=_Profile(),
            clock=_Clock(),
            spirit_vein_multiplier=lambda: 1.2,
        )

    def tearDown(self):
        self.temp.cleanup()

    def query(self, sql, params=()):
        with DatabaseUnitOfWork(self.player) as uow:
            return uow.query_one(sql, params)


    @staticmethod
    def query_on(database, sql):
        with DatabaseUnitOfWork(database) as uow:
            return uow.query_one(sql)


if __name__ == "__main__":
    unittest.main()
