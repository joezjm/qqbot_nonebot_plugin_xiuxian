from tests import mysql_client

import nonebot

nonebot.init()


def test_admin_facade_no_longer_constructs_legacy_item_batch_service():
    from nonebot_plugin_xiuxian_2.features.admin.presentation import admin_commands as xiuxian_admin

    assert not hasattr(xiuxian_admin, "_admin_item_batch_grant_service_instance")
    assert "AdminItemBatchGrantService" not in xiuxian_admin.__dict__

def test_admin_item_batch_entry_uses_application():
    source = open('nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py', encoding="utf-8").read()
    start = source.index("async def cz_")
    handler = source[start:source.index("@hmll.handle", start)]
    assert "admin_asset_application.find_running_item_batch(" in handler
    assert "admin_asset_application.adjust_item_batch(" in handler
    assert "admin_application.grant_item_batch(" not in handler

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import AdminItemBatchGrantService


def create_database(tmp_path):
    database = tmp_path / "game.db"
    conn = mysql_client.connect(database)
    conn.commit(); conn.close()
    return database


