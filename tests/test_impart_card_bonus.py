import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart.transaction_service import CardComposeService
from nonebot_plugin_xiuxian_2.features.impart.transaction_service import CardDisassembleService
from nonebot_plugin_xiuxian_2.features.impart.card_bonus import (
    BONUS_FIELDS,
    calculate_card_bonuses,
    refresh_card_bonuses,
)
from nonebot_plugin_xiuxian_2.features.impart.impart_card_bonus import (
    calculate_card_bonuses as calculate_legacy_card_bonuses,
)
from nonebot_plugin_xiuxian_2.features.impart.impart_uitls import (
    format_impart_percent,
    get_impart_card_description,
    re_impart_data,
)
from nonebot_plugin_xiuxian_2.features.impart.impart_data import IMPART_DATA
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_card_operations,
    apply_impart_exact_crystal_balances,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class CardBonusRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "impart.db"
        fields = "impart_two_exp REAL,impart_exp_up REAL,impart_atk_per REAL,impart_hp_per REAL,impart_mp_per REAL,boss_atk REAL,impart_know_per REAL,impart_burst_per REAL,impart_mix_per REAL,impart_reap_per REAL"
        with db_backend.transaction(self.db) as conn:
            conn.execute("DROP TABLE xiuxian_impart")
            conn.execute("DROP TABLE xiuxian_impart")
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "攻击卡", 9))
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "气血卡", 4))
            conn.execute("INSERT INTO xiuxian_impart VALUES (%s,%s,0,0,99,99,0,0,0,0,0,0)", ("u", 0))
        with DatabaseUnitOfWork(self.db) as uow:
            apply_impart_card_operations(uow)
            apply_impart_exact_crystal_balances(uow)
        self.defs = {"攻击卡": {"type": "impart_atk_per", "vale": 0.1}, "气血卡": {"type": "impart_hp_per", "vale": 0.2}}

    def tearDown(self):
        self.temp.cleanup()

    def bonuses(self):
        with db_backend.connection(self.db) as conn:
            return tuple(map(float, conn.execute("SELECT impart_atk_per,impart_hp_per FROM xiuxian_impart WHERE user_id=%s", ("u",)).fetchone()))


if __name__ == "__main__":
    unittest.main()
