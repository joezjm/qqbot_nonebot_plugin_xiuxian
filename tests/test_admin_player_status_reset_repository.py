from __future__ import annotations

import json
from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin.application import AdminApplication
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_player_status_batch_reset
from nonebot_plugin_xiuxian_2.features.admin.player_status_reset_repository import AdminPlayerStatusResetSqlRepository


def _database(path: Path) -> None:
    with DatabaseUnitOfWork(path) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('u',101,1,2,3,4)")
        apply_admin_player_status_batch_reset(uow)


def _state(path: Path) -> tuple[int, int, int, int, int]:
    with DatabaseUnitOfWork(path, read_only=True) as uow:
        row = uow.query_one(
            "SELECT exp,hp,mp,atk,user_stamina FROM user_xiuxian WHERE user_id='u'"
        )
    return tuple(row.values())


def test_default_single_handler_routes_snapshot_and_reset_through_application() -> None:
    source_path = ((Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2")) / 'features/admin/presentation/admin_commands.py'
    source = source_path.read_text(encoding="utf-8")
    start = source.index("async def restate_")
    handler = source[start:source.index("@set_xiuxian.handle", start)]
    single = handler[handler.index("if give_qq:"):]
    assert "get_user_profile_by_name(nick_name)" in handler
    assert "admin_application.player_status_snapshot(" in single
    assert "admin_application.reset_player_status(" in single
    assert "_admin_player_status_reset_service().snapshot(" not in single
    assert "_sql_message().get_user_info_with_name(nick_name)" not in handler
    assert "schema_missing" in single
