"""Real command-path coverage for sect weekly reward claims."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_sect_body import seed_sect, sect_module
from tests.parameter_cases_guishi_return import integrity
from tests.parameter_cases_sect_daily import (
    message_contract as task_message_contract,
    setup as task_setup,
    task_command,
)


def weekly_manager():
    from nonebot_plugin_xiuxian_2.features.sect.sect_weekly import (
        SECT_WEEKLY_GOALS,
    )
    from nonebot_plugin_xiuxian_2.features.sect.presentation.sect_weekly_commands import (
        sect_weekly_goal_manager,
    )

    return SECT_WEEKLY_GOALS, sect_weekly_goal_manager


def task_week_key(task):
    from datetime import date

    from nonebot_plugin_xiuxian_2.core.periods import get_weekly_key

    return get_weekly_key(date.fromisoformat(str(task["period"])))


def complete_goals(probe, sect_id, definitions=None):
    goals, manager = weekly_manager()
    for goal in definitions or goals:
        changed = manager.record_event(
            "900001", goal.event_keys[0], goal.target, {"sect_id": sect_id}
        )
        assert any(row["goal_key"] == goal.key and row["completed"] for row in changed), (
            goal.key,
            changed,
        )
    return goals, manager, manager.current_week_key()


def weekly_snapshot(probe, sect_id, week_key):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return (
        probe.rows(game, "SELECT stone,exp,sect_contribution FROM user_xiuxian WHERE user_id='900001'"),
        probe.rows(game, "SELECT sect_scale,sect_materials FROM sects WHERE sect_id=?", (sect_id,)),
        probe.rows(game, "SELECT goods_id,goods_num,bind_num FROM back WHERE user_id='900001' ORDER BY goods_id"),
        probe.rows(
            game,
            "SELECT goal_key,claimed_users FROM sect_weekly_goal WHERE sect_id=? AND week_key=? ORDER BY goal_key",
            (sect_id, week_key),
        ),
        probe.rows(game, "SELECT operation_id,payload,result_json FROM sect_weekly_reward_operations ORDER BY operation_id"),
        probe.rows(player, "SELECT integral FROM boss_limit WHERE user_id='900001'"),
    )


async def transport_contract(reply):
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils

    event = SimpleNamespace(get_user_id=lambda: "900001")
    for onebot, markdown, send_fails in (
        (True, True, False),
        (False, False, False),
        (False, True, False),
        (False, True, True),
    ):
        bot = SimpleNamespace(
            adapter=SimpleNamespace(get_name=lambda: "OneBot V11" if onebot else "QQ")
        )
        config = SimpleNamespace(
            markdown_status=markdown,
            markdown_id="",
            markdown_id2="",
            markdown_button_status=False,
            at_sender=False,
            message_optimization=False,
            img=False,
        )
        plain = AsyncMock()
        markdown_send = AsyncMock(
            side_effect=RuntimeError("isolated weekly reply failure") if send_fails else None
        )
        with patch.object(utils, "XiuConfig", return_value=config), patch.object(
            utils, "get_chat_scene", return_value="group"
        ), patch.object(utils, "is_group_event", return_value=True), patch.object(
            utils, "get_real_id_async", new=AsyncMock(return_value="")
        ), patch.object(utils, "_send_event_message", plain), patch.object(
            utils, "_send_markdown_or_keyboard", markdown_send
        ):
            await utils.handle_send(
                bot, event, reply, md_type="宗门", k1="周常", v1="宗门周常"
            )
        if onebot or not markdown or send_fails:
            plain.assert_awaited_once()
            assert plain.call_args.kwargs["message"] == reply
        else:
            markdown_send.assert_awaited_once()
            rendered = str(markdown_send.call_args.args[2])
            assert "领取成功" in rendered or "写入未完成" in rendered
        if onebot:
            markdown_send.assert_not_awaited()

