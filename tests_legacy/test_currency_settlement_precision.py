from __future__ import annotations

from tests import mysql_client
import unittest

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from tests import test_xianshi_fast_purchase_stamina_transaction as trade_fixture
from tests import test_legacy_numeric_purchases as shop_fixture
from tests import test_activity_point_shop_purchase_repository as activity_fixture
from nonebot_plugin_xiuxian_2.features.boss.integral_repository import BossIntegralSqlRepository
from tests import test_bank_deposit_application as bank_fixture
from tests import test_trade_guishi_deposit_repository as guishi_fixture
from tests import test_trade_guishi_withdraw_repository as withdraw_fixture
from tests import test_xianshi_listing_feature as listing_fixture
from tests import test_sect_shop_repository as sect_fixture
from tests import test_admin_asset_stone_repository as admin_fixture
from tests import test_stone_gift_feature_stone_gift_service as gift_fixture


class XianshiCurrencyPrecisionTests(unittest.TestCase):
    setUp = trade_fixture.XianshiFastPurchaseStaminaTransactionTests.setUp
    tearDown = trade_fixture.XianshiFastPurchaseStaminaTransactionTests.tearDown
    scalar = trade_fixture.XianshiFastPurchaseStaminaTransactionTests.scalar
    purchase = trade_fixture.XianshiFastPurchaseStaminaTransactionTests.purchase


    def snapshot(self):
        with mysql_client.connect(self.database) as conn:
            return list(conn.iterdump())


class PointShopCurrencyPrecisionTests(unittest.TestCase):
    setUp = shop_fixture.LegacyNumericPurchaseTests.setUp
    purchase = shop_fixture.LegacyNumericPurchaseTests.purchase
    status = staticmethod(shop_fixture.LegacyNumericPurchaseTests.status)

    def group(self, kind, value, suffix=""):
        group = shop_fixture.LegacyNumericPurchaseTests.setup_group(self, kind, bind_sqlite_param(value, exact=True), suffix)
        _, _, player, table, column = group
        with mysql_client.connect(player) as conn:
            conn.execute(f"ALTER TABLE {table} RENAME TO legacy_fixture")
            conn.execute(f"CREATE TABLE {table}(user_id TEXT PRIMARY KEY,{column} INTEGER,weekly_purchases TEXT)")
            conn.execute(f"INSERT INTO {table} SELECT * FROM legacy_fixture")
            conn.execute("DROP TABLE legacy_fixture")
        return group

    def test_real_integer_affinity_purchase_and_receipt_replay(self):
        for kind in ("training", "arena", "boss", "tower"):
            with self.subTest(asset=kind):
                value = 10**30 + 1
                group = self.group(kind, value)
                first = self.purchase(group, value)
                self.assertEqual("applied", self.status(first))
                with mysql_client.connect(group[2]) as conn:
                    self.assertEqual(value - 20, as_int_like(conn.execute(
                        f"SELECT {group[4]} FROM {group[3]}").fetchone()[0]))
                replay = self.purchase(group, value)
                self.assertEqual("duplicate", self.status(replay))
                field = {"boss": "integral", "tower": "score", "arena": "honor_points", "training": "points"}[kind]
                self.assertEqual(value - 20, replay[field] if isinstance(replay, dict) else getattr(replay, field))


    def test_point_wallet_bad_real_is_specific_and_zero_write(self):
        from nonebot_plugin_xiuxian_2.core.errors import DomainError
        for kind, field in [('training', 'training_points'), ('arena', 'arena_honor'), ('boss', 'boss_integral'), ('tower', 'tower_score')]:
            with self.subTest(asset=kind):
                group = self.group(kind, 100, kind)
                with mysql_client.connect(group[2]) as conn:
                    conn.execute(f'UPDATE {group[3]} SET {group[4]}=?', (float(2**63),))
                    player_before = list(conn.iterdump())
                with mysql_client.connect(group[1]) as conn:
                    game_before = list(conn.iterdump())
                with self.assertRaises(DomainError) as caught:
                    self.purchase(group, 2**63)
                self.assertEqual(field + '_precision_lost_real', caught.exception.details['reason'])
                for database, before in ((group[1], game_before), (group[2], player_before)):
                    with mysql_client.connect(database) as conn:
                        self.assertEqual(before, list(conn.iterdump()))


class ActivityCurrencyPrecisionTests(unittest.TestCase):
    setUp = activity_fixture.ActivityPointShopPurchaseRepositoryTests.setUp
    tearDown = activity_fixture.ActivityPointShopPurchaseRepositoryTests.tearDown
    purchase = activity_fixture.ActivityPointShopPurchaseRepositoryTests.purchase
    rewards = activity_fixture.ActivityPointShopPurchaseRepositoryTests.rewards


class BankCurrencyPrecisionTests(unittest.TestCase):
    setUp = bank_fixture.BankDepositApplicationTests.setUp
    tearDown = bank_fixture.BankDepositApplicationTests.tearDown


class GuishiCurrencyPrecisionTests(unittest.TestCase):
    setUp = guishi_fixture.GuishiDepositSqlRepositoryTests.setUp
    tearDown = guishi_fixture.GuishiDepositSqlRepositoryTests.tearDown
    deposit = guishi_fixture.GuishiDepositSqlRepositoryTests.deposit


class SectCurrencyPrecisionTests(unittest.TestCase):
    setUp = sect_fixture.SectShopRepositoryTests.setUp
    tearDown = sect_fixture.SectShopRepositoryTests.tearDown


class AdminCurrencyPrecisionTests(unittest.TestCase):
    pass


class GiftCurrencyPrecisionTests(unittest.TestCase):
    setUp = gift_fixture.StoneGiftApplicationTests.setUp
    tearDown = gift_fixture.StoneGiftApplicationTests.tearDown
    balances = gift_fixture.StoneGiftApplicationTests.balances


class ListingCurrencyPrecisionTests(unittest.TestCase):
    setUp = listing_fixture.XianshiListingFeatureTests.setUp
    tearDown = listing_fixture.XianshiListingFeatureTests.tearDown
    list_items = listing_fixture.XianshiListingFeatureTests.list_items
    scalar = listing_fixture.XianshiListingFeatureTests.scalar


class GuishiWithdrawalCurrencyPrecisionTests(unittest.TestCase):
    setUp = withdraw_fixture.GuishiWithdrawSqlRepositoryTests.setUp
    tearDown = withdraw_fixture.GuishiWithdrawSqlRepositoryTests.tearDown
    withdraw = withdraw_fixture.GuishiWithdrawSqlRepositoryTests.withdraw

if __name__ == "__main__":
    unittest.main()
