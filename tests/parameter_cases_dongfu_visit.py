"""Bounded real-command coverage for visiting cave rewards."""

from unittest.mock import patch

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    probe.seed(
        player,
        "INSERT INTO dongfu_status(user_id,built,node_name,node_type) VALUES(?,1,'诊断水域','水域') "
        "ON CONFLICT(user_id) DO UPDATE SET built=1,node_name=excluded.node_name,node_type=excluded.node_type",
        ("900001",),
    )
    probe.seed(
        player,
        "INSERT INTO dongfu_status(user_id,built,node_name,node_type) VALUES(?,1,'诊断矿脉','矿脉') "
        "ON CONFLICT(user_id) DO UPDATE SET built=1,node_name=excluded.node_name,node_type=excluded.node_type",
        ("900002",),
    )
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "wallets": probe.rows(
            game,
            "SELECT user_id,stone,user_stamina FROM user_xiuxian "
            "WHERE user_id IN ('900001','900002') ORDER BY user_id",
        ),
        "caves": probe.rows(
            player,
            "SELECT user_id,built,node_type FROM dongfu_status "
            "WHERE user_id IN ('900001','900002') ORDER BY user_id",
        ),
        "receipts": probe.rows(
            game,
            "SELECT operation_id,payload,gain FROM dongfu_visit_reward_operations "
            "ORDER BY operation_id",
        ),
    }


async def _command(probe, *, number, gain=12345, abort=False, event_type="group",
                   actor="900001", target="诊断对手"):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    with patch.object(module.runtime_random, "randint", return_value=gain):
        reply = await probe.command(
            "拜访道友", "拜访道友" + (f" {target}" if target else ""), number=number,
            actor=actor, allow_exception=True, event_type=event_type,
        )
    call = probe.calls[-1]
    traces = "\n".join(call["errors"])
    if abort:
        assert "IntegrityError: visit reward refused" in traces and "Traceback" in traces, call
        assert "定位号" in reply and "visit reward refused" not in reply, reply
    else:
        assert call["errors"] == [], call
    return reply

