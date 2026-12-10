from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from datetime import date
from pathlib import Path
import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_purchase, apply_arena_purchase_receipt
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_purchase
from nonebot_plugin_xiuxian_2.features.boss.repository import BossPurchaseSqlRepository
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_purchase_operations
from nonebot_plugin_xiuxian_2.features.training.purchase_repository import TrainingPurchaseSqlRepository
from nonebot_plugin_xiuxian_2.features.tower.migrations import apply_tower_purchase
from nonebot_plugin_xiuxian_2.features.tower.repository import TowerPurchaseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class LegacyNumericPurchaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.weekly = {'_last_reset': '2026-11-11'}

    def setup_group(self, kind, value, suffix=''):
        game, player = self.root / (kind + suffix + '-game.db'), self.root / (kind + suffix + '-player.db')
        table, column, migration, cls = {
            'training': ('training', 'points', apply_training_purchase_operations, TrainingPurchaseSqlRepository),
            'arena': ('arena', 'honor_points', apply_arena_purchase, ArenaChallengePurchaseSqlRepository),
            'boss': ('boss_limit', 'integral', apply_boss_purchase, BossPurchaseSqlRepository),
            'tower': ('tower', 'score', apply_tower_purchase, TowerPurchaseSqlRepository),
        }[kind]
        with DatabaseUnitOfWork(game) as uow:
            uow.execute('DROP TABLE arena_purchase_operations')
            uow.execute("INSERT INTO user_xiuxian VALUES('u')")
            uow.execute('DROP TABLE arena_purchase_operations')
            migration(uow)
            if kind == 'arena':
                apply_arena_purchase_receipt(uow)
        with DatabaseUnitOfWork(player) as uow:
            uow.execute(f'CREATE TABLE {table}(user_id TEXT PRIMARY KEY,{column} TEXT,weekly_purchases TEXT)')
            uow.execute(f'INSERT INTO {table} VALUES(?,?,?)', ('u', value, json.dumps(self.weekly)))
            if kind == 'boss':
                uow.execute('DROP TABLE arena_purchase_operations')
                uow.execute('INSERT INTO boss VALUES(?,?)', ('u', json.dumps(self.weekly)))
        repo = cls(game, player)
        return repo, game, player, table, column

    def purchase(self, group, expected, operation='op'):
        repo, _game, _player, table, _column = group
        if table == 'training':
            return repo.purchase(operation, 'u', item_id=1, item_name='item', item_type='type', quantity=2,
                unit_cost=10, weekly_limit=9, expected_points=expected, expected_weekly_purchases=self.weekly,
                max_goods_num=99, bind_flag=1, today=date(2026, 11, 11))
        args = (operation, 'u', 1, 'item', 'type', 2, 10, 9, expected, self.weekly, 99)
        if table == 'arena':
            return repo.purchase(*args, 1, today=date(2026, 11, 11))
        return repo.purchase(*args, today=date(2026, 11, 11))

    @staticmethod
    def status(result):
        return result['status'] if isinstance(result, dict) else result.status

    @staticmethod
    def snapshot(group):
        result = []
        for path in group[1:3]:
            with mysql_client.connect(path) as conn:
                result.append(list(conn.iterdump()))
        return result

    def test_text_balances_settle_once_and_replay(self):
        for kind in ('training', 'arena', 'boss', 'tower'):
            for index, value in enumerate(('100', '1e2', '100000000000000000001')):
                with self.subTest(kind=kind, value=value):
                    group = self.setup_group(kind, value, str(index))
                    expected = as_int_like(value)
                    self.assertEqual('applied', self.status(self.purchase(group, expected)))
                    before = self.snapshot(group)
                    self.assertEqual('duplicate', self.status(self.purchase(group, expected)))
                    self.assertEqual(before, self.snapshot(group))
                    with mysql_client.connect(group[2]) as conn:
                        self.assertEqual(expected - 20, as_int_like(conn.execute(f'SELECT {group[4]} FROM {group[3]}').fetchone()[0]))


if __name__ == '__main__':
    unittest.main()
