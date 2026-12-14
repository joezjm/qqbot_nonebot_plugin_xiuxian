"""Real legacy engine rejection, recovery and historical replay contracts for stored items."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests import test_trade_guishi_take_repository as fixtures


class GuishiTakeRecoveryTests(unittest.TestCase):
    setUp = fixtures.GuishiStoredItemTakeRepositoryTests.setUp
    tearDown = fixtures.GuishiStoredItemTakeRepositoryTests.tearDown
    take = fixtures.GuishiStoredItemTakeRepositoryTests.take
    state = fixtures.GuishiStoredItemTakeRepositoryTests.state

    def snapshot(self):
        with DatabaseUnitOfWork(self.trade_database, read_only=True) as uow:
            account = uow.query_all('SELECT * FROM guishi_info')
        with DatabaseUnitOfWork(self.game_database, read_only=True) as uow:
            return account, uow.query_all('SELECT * FROM back'), uow.query_all('SELECT * FROM guishi_take_item_operations')


    def test_application_policy_uses_local_weekend_and_replays_before_current_state(self):
        from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
        clock = fixtures.FixedClock()
        application = TradeApplication(self.game_database, self.trade_database, clock=clock)
        args = dict(operation_id='weekend', user_id='user', goods_id=1001, item_name='测试法器',
                    goods_type='装备', max_goods_num=99)
        before = self.snapshot()
        with patch.object(clock, 'now', return_value=datetime(2026, 11, 20, 15, 59, tzinfo=timezone.utc)):
            self.assertEqual(application.guishi_take_stored_item(**args).status, 'weekend_closed')
        self.assertEqual(self.snapshot(), before)
        with patch.object(clock, 'now', return_value=datetime(2026, 11, 20, 16, tzinfo=timezone.utc)):
            self.assertEqual(application.guishi_take_stored_item(**args).status, 'taken')
        after = self.snapshot()
        with patch.object(clock, 'now', return_value=datetime(2026, 11, 22, 16, tzinfo=timezone.utc)):
            self.assertEqual(application.guishi_take_stored_item(**args).status, 'duplicate')
            self.assertEqual(application.guishi_take_stored_item(**{**args, 'operation_id': 'new'}).status, 'weekend_closed')
        self.assertEqual(self.snapshot(), after)


if __name__ == '__main__':
    unittest.main()
