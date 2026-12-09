import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.lunhui.transaction_service import LunhuiSettlementService
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_exact_crystal_balances
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def test_lunhui_facade_defers_sql_manager_construction():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/lunhui/presentation/lunhui_commands.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in source
    assert "def _sql_message(" in source
    assert source.count("_sql_message().get_user_info_with_id(") == 7
    assert "sql_message = XiuxianDateManage()" not in source


