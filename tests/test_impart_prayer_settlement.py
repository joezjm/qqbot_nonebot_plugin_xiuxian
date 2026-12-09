from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart.transaction_service import (
    ImpartPrayerSettlementService,
)
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


BONUS_COLUMNS = (
    "impart_two_exp REAL,impart_exp_up REAL,impart_atk_per REAL,"
    "impart_hp_per REAL,impart_mp_per REAL,boss_atk REAL,impart_know_per REAL,"
    "impart_burst_per REAL,impart_mix_per REAL,impart_reap_per REAL"
)


class ImpartPrayerSettlementTests(unittest.TestCase):


    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.sqlite3"
        self.impart = root / "impart.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s)", ("u", 20005, 5, 4))
        with db_backend.transaction(self.impart) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "A", 1))
            conn.execute("INSERT INTO xiuxian_impart VALUES (%s,0,0,0,0,0,0,0,0,0,0)", ("u",))
        self.service = ImpartPrayerSettlementService(self.game, self.impart)
        self.definitions = {
            "A": {"type": "impart_atk_per", "vale": 0.1},
            "B": {"type": "impart_hp_per", "vale": 0.2},
        }

    def tearDown(self):
        self.temp.cleanup()

    def settle(self, operation="prayer", quantity=3, cards=("A", "A", "B")):
        return self.service.settle(
            operation, "u", 20005, quantity, cards, self.definitions
        )

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = tuple(conn.execute("SELECT goods_num,bind_num FROM back").fetchone())
        with db_backend.connection(self.impart) as conn:
            cards = dict(conn.execute("SELECT card_name,quantity FROM impart_cards").fetchall())
            bonuses = tuple(
                map(
                    float,
                    conn.execute(
                        "SELECT impart_atk_per,impart_hp_per FROM xiuxian_impart WHERE user_id=%s",
                        ("u",),
                    ).fetchone(),
                )
            )
        return item, cards, bonuses


if __name__ == "__main__":
    unittest.main()
