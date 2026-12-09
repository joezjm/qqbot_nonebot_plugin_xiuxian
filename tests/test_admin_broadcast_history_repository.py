from __future__ import annotations

from tests import mysql_client
from datetime import datetime

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin.broadcast_history_repository import AdminBroadcastHistoryRepository


NOW = datetime(2026, 10, 7, 12, 0, 0)


@pytest.fixture
def history(tmp_path):
    database = tmp_path / "message.db"
    with DatabaseUnitOfWork(database) as uow:
        pass
    return AdminBroadcastHistoryRepository(database)


def _insert(history, **changes):
    values = {
        "adapter": "QQ", "bot_id": "bot-a", "direction": "recv", "scene": "group",
        "group_id": "group-a", "user_id": "user-a", "message_id": "message-a",
        "created_at": "2026-10-07 11:59:30", "content": "not needed for broadcast targets",
    }
    values.update(changes)
    with DatabaseUnitOfWork(history.database) as uow:
        uow.execute(
            "INSERT INTO messages(adapter,bot_id,direction,scene,group_id,user_id,message_id,created_at,content) "
            "VALUES(?,?,?,?,?,?,?,?,?)", tuple(values.values()),
        )


@pytest.mark.parametrize("adapter", ["QQ", "OneBot V11"])
@pytest.mark.parametrize("kind,expected", [
    ("group", {"group", "channel_group"}),
    ("private", {"private", "channel_private"}),
    ("global", {"group", "channel_group", "private", "channel_private"}),
    ("invalid", set()),
])
def test_kind_selects_only_eligible_scenes(history, adapter, kind, expected):
    for scene in ("group", "channel_group", "private", "channel_private", "unknown"):
        _insert(history, adapter=adapter, scene=scene)
    assert {target["scene"] for target in history.targets(adapter, "bot-a", kind, NOW)} == expected


@pytest.mark.parametrize("adapter", ["unsupported", "OneBot V12", "unsupported-v11", "unknownv11", "qq"])
def test_unsupported_adapter_returns_no_targets(history, adapter):
    _insert(history, adapter=adapter)
    assert history.targets(adapter, "bot-a", "global", NOW) == []


