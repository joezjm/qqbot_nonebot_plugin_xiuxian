from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tianti_training.repository import TiantiProfileReader, TiantiProfileSqlReader


class Profile:
    def default_data(self):
        return {
            "tianti_level": "one", "tianti_hp": 0, "last_settle_time": None,
            "medicine_last_time": None, "medicine_end_time": None,
            "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }

    def clean(self, row):
        data = self.default_data()
        data.update({key: row[key] for key in data if row and row.get(key) is not None})
        data["tianti_hp"] = max(0, int(data.get("tianti_hp", 0) or 0))
        return data


class TiantiProfileSqlReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "player.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
        self.reader = TiantiProfileSqlReader(self.database, profile_reader=Profile())

    def tearDown(self):
        self.tmp.cleanup()


    def test_missing_schema_fails_without_creating_it(self):
        empty_database = Path(self.tmp.name) / "empty.db"
        mysql_client.connect(empty_database).close()
        reader = TiantiProfileSqlReader(empty_database, profile_reader=Profile())
        with self.assertRaisesRegex(RuntimeError, "run migrations"):
            reader.read("u")
        with mysql_client.connect(empty_database) as conn:
            self.assertIsNone(
                conn.execute("SELECT name FROM sqlite_master WHERE name='tianti_info'").fetchone()
            )


    def test_profile_cap_uses_the_next_rank_and_closing_multiplier(self):
        data_directory = Path(self.tmp.name) / "cap-xiuxian"
        training_directory = data_directory / "炼体"
        training_directory.mkdir(parents=True)
        (training_directory / "炼体境界.json").write_text(
            json.dumps({
                "凡体": {"rank": 1, "need_hp": 0},
                "炼体境": {"rank": 2, "need_hp": 100},
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (training_directory / "炼体窍穴.json").write_text("{\"窍穴\": []}", encoding="utf-8")
        profile = TiantiProfileReader(data_directory, closing_multiplier=2.0)
        reader = TiantiProfileSqlReader(self.database, profile_reader=profile)

        self.assertEqual(reader.cap({"tianti_level": "凡体"}), 200)
        self.assertEqual(reader.cap({"tianti_level": "炼体境"}), 10**30)


if __name__ == "__main__":
    unittest.main()
