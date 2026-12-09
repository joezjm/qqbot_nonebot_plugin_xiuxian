"""Bounded real-command reproduction for cave patrol settlement."""

from datetime import datetime, timezone
from unittest.mock import patch

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    probe.seed(player, "INSERT INTO dongfu_status(user_id,built,node_type,patrol_date,patrol_count,patrol_guard) "
               "VALUES('900001',1,'水域','2026-11-22',0,0) ON CONFLICT(user_id) DO UPDATE SET "
               "built=1,node_type='水域',patrol_date='2026-11-22',patrol_count=0,patrol_guard=0")
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "players": probe.rows(game, "SELECT * FROM user_xiuxian ORDER BY user_id"),
        "inventory": probe.rows(game, "SELECT * FROM back ORDER BY user_id,goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_patrol_operations ORDER BY operation_id"),
    }


async def _command(probe, *, number, now=None, text="洞府巡山", command="洞府巡山", abort=False,
                   reward_roll=0, stone_roll=100000, **kwargs):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    with (patch.object(module.runtime_clock, "now", return_value=now or datetime(2026, 11, 22, 12, tzinfo=timezone.utc)),
          patch.object(module.runtime_random, "random", return_value=reward_roll),
          patch.object(module.runtime_random, "randint", return_value=stone_roll)):
        reply = await probe.command(command, text, number=number, allow_exception=True, **kwargs)
    if abort:
        errors = "\n".join(probe.calls[-1]["errors"])
        assert "IntegrityError: patrol refused" in errors and "Traceback" in errors, probe.calls[-1]
    else:
        assert probe.calls[-1]["errors"] == [], probe.calls[-1]
    return reply

