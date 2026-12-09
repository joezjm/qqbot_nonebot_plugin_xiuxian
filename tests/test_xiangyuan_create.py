from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    XiangyuanSettlementService,
)
from tests.test_db_backend import db_backend


def test_xiangyuan_facade_defers_settlement_service_construction():
    xiangyuan = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.xiangyuan"
    )
    assert xiangyuan._xiangyuan_settlement_service_instance is None
    assert xiangyuan._items_instance is None


def test_xiangyuan_facade_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/xiangyuan.py'
    ).read_text(encoding="utf-8")
    assert "_xiangyuan_settlement_service_instance = None" in source
    assert "def _xiangyuan_settlement_service(" in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "legacy_base_xiangyuan" in source
    assert "_xiangyuan_settlement_service().get_group(" in source
    assert "_xiangyuan_settlement_service().create(" in source
    assert "_xiangyuan_settlement_service().claim(" in source
    assert "_xiangyuan_settlement_service().clear_all(" in source
    assert "xiangyuan_settlement_service.create(" not in source
    assert "xiangyuan_settlement_service.claim(" not in source
    assert "items = Items()" not in source
    assert "def _items(" in source
    assert "_items().get_data_by_item_name(" in source


def test_base_facade_does_not_construct_unused_item_catalog_at_import():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
    ).read_text(encoding="utf-8")
    assert "from ..xiuxian_utils.item_json import Items" not in source
    assert "items = Items()" not in source


def test_xiangyuan_facade_defers_sql_manager_construction():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/xiangyuan.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in source
    assert "def _sql_message(" in source
    assert "_sql_message().get_user_info_with_id(" in source
    assert "_sql_message().goods_num(" in source
    assert "sql_message = XiuxianDateManage()" not in source


class XiangyuanCreateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("giver", 5_000_000))
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO back VALUES (%s,%s,%s,%s,%s,'','',%s,%s)",
                ("giver", 101, "符剑", "装备", 4, 1, 0),
            )
        self.service = XiangyuanSettlementService(self.game, self.player)
        self.items = [{"goods_id": 101, "name": "符剑", "type": "装备", "quantity": 2}]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id='giver'").fetchone()[0])
            goods = int(conn.execute("SELECT goods_num FROM back WHERE user_id='giver' AND goods_id=101").fetchone()[0])
            gifts = int(conn.execute("SELECT COUNT(*) FROM xiangyuan_gifts").fetchone()[0]) if conn.table_exists("xiangyuan_gifts") else 0
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT send_count FROM xiangyuan_limit WHERE user_id='giver'").fetchone() if conn.table_exists("xiangyuan_limit") else None
            count = int(row[0]) if row else 0
        return stone, goods, gifts, count


if __name__ == "__main__":
    unittest.main()
