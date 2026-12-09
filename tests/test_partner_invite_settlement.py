import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerCultivationService
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerInviteService
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerProtectionService
from tests.test_db_backend import db_backend


class PartnerInviteSettlementTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("DELETE FROM partner_cultivation_invites")
            conn.executemany("INSERT INTO user_xiuxian VALUES(%s,%s,0,1,1,1,0)", [("a", 1000), ("b", 2000)])
        with db_backend.transaction(self.player) as conn:
            conn.execute("DELETE FROM partner_cultivation_invites")
            conn.executemany("INSERT INTO partner VALUES(%s,NULL,0)", [("a",), ("b",)])
            conn.execute("DELETE FROM partner_cultivation_invites")
            conn.executemany("INSERT INTO partner_two_exp_usage VALUES(%s,0)", [("a",), ("b",)])
            PartnerProtectionService.ensure_schema(conn)
            PartnerInviteService.ensure_schema(conn)
        self.invites = PartnerInviteService(self.player)
        self.settlement = PartnerCultivationService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def settle(self, operation="op"):
        return self.settlement.apply(
            operation, "a", "b", expected_exp_1=1000, expected_exp_2=2000,
            exp_1=100, exp_2=200, used_count=2, power_1=1, power_2=2,
            hp_1=3, mp_1=4, atk_1=5, hp_2=6, mp_2=7, atk_2=8,
            invite_id="i1", expected_used_count_1=0, expected_used_count_2=0,
        )


if __name__ == "__main__":
    unittest.main()
