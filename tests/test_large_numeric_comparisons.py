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

    def test_economy_grants_storage_matrix(self):
        repo = PlayerEconomySqlRepository(self.database)
        for value in VALUES:
            with self.subTest(value=value):
                self.insert(value)
                expected = as_int_like(value)
                result = repo.grant_experience('u', 10**20, max_exp=10**32, expected_exp=expected)
                self.assertEqual('applied', result.status)
                self.assertEqual(expected + 10**20, result.value)
                self.assertEqual('state_changed', repo.grant_experience('u', 1, max_exp=10**32, expected_exp=expected).status)
        for value in MONEY_VALUES:
            with self.subTest(money=value):
                self.insert(value, safe_wallet=True)
                result = repo.grant_stone('u', 10**20)
                self.assertEqual(('applied', as_int_like(value) + 10**20), (result.status, result.value))
                with DatabaseUnitOfWork(self.database, read_only=True) as uow:
                    self.assertEqual(result.value, as_int_like(uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id='u'")['stone']))

    def test_admin_joint_snapshot_storage_matrix_and_replay(self):
        repo = AdminLevelChangeSqlRepository(self.database)
        for index, value in enumerate(VALUES):
            with self.subTest(value=value):
                self.insert(value)
                expected = ('old', *([as_int_like(value)] * 5), 'root', 0)
                args = (f'level-{index}', 'admin', 'u', expected, 'new', 10**25, 2.0, 1.0)
                self.assertEqual('applied', repo.change(*args).status)
                self.assertEqual('duplicate', repo.change(*args).status)

    def test_admin_exact_changes_rejected_with_reason(self):
        repo = AdminLevelChangeSqlRepository(self.database)
        for value in (2**53 + 1, '1.00000000000000000000000000001e29'):
            for offset, field in enumerate(('exp', 'hp', 'mp', 'atk', 'power'), 1):
                with self.subTest(value=value, field=field):
                    self.insert(value)
                    expected = ['old', *([as_int_like(value)] * 5), 'root', 0]
                    expected[offset] -= 1
                    result = repo.change('stale', 'admin', 'u', expected, 'new', 1000, 2, 1)
                    self.assertEqual(('state_changed', f'{field}_changed'), (result.status, result.reason))


    def test_vitals_cas_preserves_exact_changes(self):
        for value in VALUES:
            with self.subTest(value=value):
                self.insert(value)
                expected = as_int_like(value)
                repo = PlayerStateRepository(self.database)
                self.assertEqual('applied', repo.update_vitals('u', 100, 100, expected_hp=expected, expected_mp=expected).status)
                self.assertEqual('state_changed', repo.update_vitals('u', 1, 1, expected_hp=expected+1).status)

    def test_training_start_complete_attached_and_idempotent(self):
        player = Path(self.temp.name) / 'player.db'
        with DatabaseUnitOfWork(player) as uow:
            uow.execute('DELETE FROM bank_accounts')
            uow.execute('DELETE FROM bank_accounts')
        with DatabaseUnitOfWork(self.database) as uow:
            apply_normal_training_game(uow)
            uow.execute('DELETE FROM bank_accounts')
        for index, value in enumerate(VALUES):
            with self.subTest(value=value):
                self.insert(value, safe_wallet=True)
                with DatabaseUnitOfWork(self.database) as uow:
                    uow.execute("INSERT OR REPLACE INTO user_cd VALUES('u',0,'0',NULL)")
                args = (f'train-{index}', 'u', 'cultivation', as_int_like(value), as_int_like(value), 10**20, 10**32, 2.0)
                self.assertEqual('started', NormalTrainingStartSqlRepository(self.database).start(*args).status)
                repo = NormalTrainingCompleteSqlRepository(self.database, player)
                self.assertEqual('applied', repo.complete(args[0], '2026-W46', 'u').status)
                self.assertEqual('duplicate', repo.complete(args[0], '2026-W46', 'u').status)

    def test_large_bank_balance_threshold_and_replay(self):
        with DatabaseUnitOfWork(self.database) as uow:
            apply_bank_accounts(uow)
        for index, value in enumerate((10**29 + 1, '1.00000000000000000000000000001e29', 2**53+1)):
            with self.subTest(value=value):
                self.insert(value)
                with DatabaseUnitOfWork(self.database) as uow:
                    uow.execute('DELETE FROM bank_accounts')
                args = dict(operation_id=f'bank-{index}', user_id='u', amount=as_int_like(value), interest=0, limit=10**32, bank_level='1', settled_at='2026-11-11')
                app = BankDepositApplication(self.database)
                self.assertEqual('applied', app.deposit(**args)['status'])
                self.assertEqual('duplicate', app.deposit(**args)['status'])


    def test_training_state_numeric_snapshot_is_canonical_and_strict(self):
        for value in MONEY_VALUES:
            with self.subTest(value=value):
                self.assertTrue(TrainingEventSqlRepository._state_matches({'points': value}, {'points': as_int_like(value)}, ('points',)))
                self.assertFalse(TrainingEventSqlRepository._state_matches({'points': value}, {'points': as_int_like(value)+1}, ('points',)))
        self.assertFalse(TrainingEventSqlRepository._state_matches({'last_time': '1e2'}, {'last_time': 100}, ('last_time',)))

    def test_invalid_numeric_operands_never_satisfy_sql_guards(self):
        invalid = ('bad', '', 'NaN', 'Infinity', '-Infinity', float('inf'), float('-inf'), b'\xff')
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            for value in invalid:
                for left, right in ((value, 0), (0, value), (value, None), (None, value)):
                    with self.subTest(left=left, right=right):
                        result = uow.query_one('SELECT xiuxian_int_cmp(?,?) AS n', (left, right))
                        self.assertIsNone(result['n'])
            self.assertEqual(0, uow.query_one('SELECT xiuxian_int_cmp(?,0) AS n', (b'0',))['n'])

    def test_invalid_numeric_balances_cannot_be_overwritten_as_zero(self):
        repo = PlayerEconomySqlRepository(self.database)
        for value in ('bad', '', 'NaN', 'Infinity', float('inf')):
            with self.subTest(value=value):
                self.insert(value)
                self.assertEqual('state_changed', repo.grant_experience('u', 1, max_exp=10**32, expected_exp=0).status)
                with self.assertRaises(DomainError) as caught:
                    repo.grant_stone('u', 1)
                self.assertEqual('stone_invalid_numeric_value', caught.exception.details['reason'])
                with DatabaseUnitOfWork(self.database, read_only=True) as uow:
                    self.assertEqual({'exp': value, 'stone': value}, uow.query_one('SELECT exp,stone FROM user_xiuxian WHERE user_id=?', ('u',)))
