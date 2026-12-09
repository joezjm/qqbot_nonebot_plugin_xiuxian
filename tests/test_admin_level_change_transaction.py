from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminLevelChangeService,
)


OLD = ("练气境初期", 6000, 3000, 6000, 600, 22800, "混沌灵根", 0)


def test_admin_facade_no_longer_constructs_legacy_level_change_service():
    from nonebot_plugin_xiuxian_2.features.admin.presentation import admin_commands as xiuxian_admin

    assert not hasattr(xiuxian_admin, "_admin_level_change_service")
    assert not hasattr(xiuxian_admin, "_admin_level_change_service_instance")

def test_admin_level_change_uses_feature_application(tmp_path):
    source = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    text = source.read_text(encoding="utf-8")
    handler = text[text.index("async def zaohua_xiuxian_"):text.index("@gmm_command.handle")]
    assert "_adjust_admin_level(" in handler
    helper = text[text.index("def _adjust_admin_level("):text.index("def _adjust_admin_root(")]
    assert "admin_asset_application.change_level(" in helper


def create_service(tmp_path):
    database = tmp_path / "game.db"
    conn = mysql_client.connect(database)
    conn.execute("INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?,?)", ("u", *OLD))
    conn.commit()
    conn.close()
    return database, AdminLevelChangeService(database)


def change(service, operation_id="level-op", expected=OLD, level="练气境圆满"):
    return service.change(operation_id, "admin", "u", expected, level, 10000, 2.6, 1.9)


