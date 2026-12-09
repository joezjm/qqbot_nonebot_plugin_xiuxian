from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.application import ImpartPkApplication
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import apply_impart_pk_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import result_failure
from nonebot_plugin_xiuxian_2.features.buff.presentation import partner
from nonebot_plugin_xiuxian_2.features.tower.repository import TowerPurchaseSqlRepository


class ImpartReasonChainTests(unittest.TestCase):
    pass


class PartnerReplyTests(unittest.IsolatedAsyncioTestCase):
    async def test_accepting_player_is_not_mistaken_for_inviter_at_limit(self):
        profiles = {'a':dict(user_name='甲',exp=100,level='练气'), 'b':dict(user_name='乙',exp=100,level='练气')}
        sender = AsyncMock()
        with patch.object(partner,'_sql_message',return_value=Mock(get_user_info_with_id=profiles.get)), \
             patch.object(partner.two_exp_cd,'find_user',side_effect=lambda uid: 0 if uid=='a' else 3), \
             patch.object(partner,'two_exp_limit',3), \
             patch.object(partner.xiuxian_impart,'get_user_impart_info_with_id',return_value={'impart_two_exp':0}), \
             patch.object(partner,'UserBuffDate',return_value=Mock(get_user_main_buff_data=Mock(return_value=None))), \
             patch.object(partner,'handle_send',sender):
            await partner.direct_two_exp(None,Mock(user_id='b'),'a','b',1,invite_id='inv')
        message = sender.call_args.args[2]
        self.assertIn('受邀人乙',message)
        self.assertIn('已用3/上限3',message)
        self.assertIn('双修令',message)

    async def test_process_read_failure_keeps_actual_reason(self):
        with patch.object(partner,'get_user_profile',side_effect=[None,dict(user_name='乙')]):
            one,two,message = await partner.process_two_exp('a','b')
        self.assertEqual((one,two),(0,0))
        self.assertIn('发起人',message)
        self.assertIn('资料不存在',message)
        self.assertNotIn('上限',message)


class TowerRejectionReplayTests(unittest.TestCase):
    pass
