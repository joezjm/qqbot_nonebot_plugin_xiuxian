from tests import mysql_client
import importlib

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminRootChangeService,
)


def test_admin_facade_no_longer_constructs_legacy_root_change_service():
    admin = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.admin.presentation.admin_commands"
    )
    assert not hasattr(admin, "_admin_root_change_service")
    assert not hasattr(admin, "_admin_root_change_service_instance")

def test_admin_root_change_uses_feature_application():
    from pathlib import Path
    source = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    text = source.read_text(encoding="utf-8")
    handler = text[text.index("async def gmm_command_"):text.index("@hmll.handle")]
    assert "_adjust_admin_root(" in handler
    helper = text[text.index("def _adjust_admin_root("):text.index("def _grant_admin_accessory(")]
    assert "admin_asset_application.change_root(" in helper


OLD = ("金灵根", "天灵根", 0, "练气境圆满", 10000, 31200, "青云")


def create_service(tmp_path):
    database = tmp_path / "game.db"
    conn = mysql_client.connect(database)
    conn.execute("INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?)", ("u", *OLD))
    conn.commit()
    conn.close()
    return database, AdminRootChangeService(database)


def change(service, operation_id="root-op", expected=OLD, root_id=8, rate=7.0):
    return service.change(operation_id, "admin", "u", expected, root_id, 2.6, rate)


def test_admin_root_change_entry_uses_feature_mapping_and_application():
    source = open(
        'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py',
        encoding="utf-8",
    ).read()
    handler = source[source.index("async def gmm_command_"):source.index("@cz.handle", source.index("async def gmm_command_"))]
    assert "AdminRootChangeSqlRepository.root_values(" in handler
    assert "_adjust_admin_root(" in handler
    assert "_admin_root_change_service_instance = None" not in source
    assert "def _admin_root_change_service(" not in source
    assert handler.index("AdminRootChangeSqlRepository.root_values(") < handler.index("_adjust_admin_root(")
    assert "_admin_operation_id(event, \"root-change\", str(user_id))" in source
