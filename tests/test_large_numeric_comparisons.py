from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.admin_asset.level_repository import AdminLevelChangeSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_realm_changes
from nonebot_plugin_xiuxian_2.features.base.economy_repository import PlayerEconomySqlRepository
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_normal_training_game
from nonebot_plugin_xiuxian_2.features.buff.training_start_repository import NormalTrainingStartSqlRepository
from nonebot_plugin_xiuxian_2.features.buff.training_complete_repository import NormalTrainingCompleteSqlRepository
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.command_receipt_repository import BankCommandReceiptRepository
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.features.player_state.repository import PlayerStateRepository
from nonebot_plugin_xiuxian_2.features.package_reward.repository import PackageRewardRepository
from nonebot_plugin_xiuxian_2.features.stone_gift.application import StoneGiftApplication
from nonebot_plugin_xiuxian_2.features.stone_gift.migrations import apply_stone_gift, apply_stone_gift_limits
from nonebot_plugin_xiuxian_2.features.stone_gift.repository import StoneGiftRepository
from nonebot_plugin_xiuxian_2.features.training.event_repository import TrainingEventSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.readonly import ReadOnlyQuery
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


VALUES = (123, 2**63 - 1, 1e29, '1.00000000000000000000000000001e29', 0, None)
MONEY_VALUES = (123, 123.0, 2**53 + 1, 2**63 - 1, 2**63 + 1,
                10**45 + 123, '1.00000000000000000000000000001e29', b'123', 0, None)


class LargeNumericComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'game.db'
        with DatabaseUnitOfWork(self.database) as uow:
            # No affinity retains historical scientific TEXT beside REAL/INTEGER.
            uow.execute('DELETE FROM bank_accounts')
            apply_admin_realm_changes(uow)
            apply_platform_schema(uow)
            apply_stone_gift(uow)
            apply_stone_gift_limits(uow)

    def insert(self, value, user_id='u', *, safe_wallet=False):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute('DELETE FROM user_xiuxian WHERE user_id=?', (user_id,))
            stone = bind_sqlite_param(as_int_like(value), exact=True) if safe_wallet else value
            uow.execute('INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?,?,?)', (user_id, 'old', value, stone, value, value, value, value, 'root', 0))


    def test_training_state_numeric_snapshot_is_canonical_and_strict(self):
        for value in MONEY_VALUES:
            with self.subTest(value=value):
                self.assertTrue(TrainingEventSqlRepository._state_matches({'points': value}, {'points': as_int_like(value)}, ('points',)))
                self.assertFalse(TrainingEventSqlRepository._state_matches({'points': value}, {'points': as_int_like(value)+1}, ('points',)))
        self.assertFalse(TrainingEventSqlRepository._state_matches({'last_time': '1e2'}, {'last_time': 100}, ('last_time',)))


