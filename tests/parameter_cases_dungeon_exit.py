"""Exit real dungeon sessions using the live manager and isolated legacy engine."""

from contextlib import contextmanager
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_team_invite import clock
from tests.parameter_cases_team_leave import integrity
from tests.parameter_cases_team_view import database_projection


@contextmanager
def live_manager():
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as module

    with patch.object(module, "runtime_clock", clock()):
        manager = module._dungeon_manager()
        with patch.object(manager, "clock", clock()):
            yield module, manager


def exploring(probe, manager):
    initial = manager.get_player_status("900001")
    assert initial["total_layers"] > 2, initial
    probe.seed(probe.context.paths.player_db,
               "UPDATE player_dungeon_status SET dungeon_status='exploring',current_layer=2 WHERE user_id='900001'")
    return probe.rows(probe.context.paths.player_db, "SELECT * FROM player_dungeon_status WHERE user_id='900001'")[0]


def unrelated(state):
    return {name: [table for table in tables if table[0]["name"] not in {"player_dungeon_status", "dungeon_session_operations"}]
            for name, tables in state.items()}

