import json
from tests import mysql_client

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.transaction_service import (
    WorldBossBattleSettlementService,
)
from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema, apply_boss_settlement
from nonebot_plugin_xiuxian_2.features.boss.repository import BossPurchaseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.core.errors import ConflictError


OLD_BOSS = {
    "name": "旧首领", "jj": "练气境", "气血": 1000, "总血量": 1000,
    "攻击": 100, "真元": 100, "max_stone": 5000, "stone": 5000,
}
NEW_BOSS = {
    "name": "新首领", "jj": "练气境", "气血": 1200, "总血量": 1200,
    "攻击": 120, "真元": 120, "max_stone": 6000, "stone": 6000,
}


def create_databases(tmp_path):
    game = tmp_path / "game.db"
    player = tmp_path / "player.db"
    activity = tmp_path / "activity.db"
    conn = mysql_client.connect(game)
    conn.execute(
        "SELECT 1"

    )
    conn.execute("SELECT 1")
    conn.execute(
        "SELECT 1"

    )
    conn.execute("INSERT INTO user_xiuxian(user_id,user_stamina,hp,mp,exp,stone) VALUES ('10001',100,2000,500,10000,2000)")
    conn.execute("INSERT INTO user_cd(user_id,last_check_info_time) VALUES ('10001','old-check')")
    conn.commit()
    conn.close()

    conn = mysql_client.connect(player)
    conn.execute("SELECT 1")
    conn.execute("SELECT 1")
    conn.execute("INSERT INTO boss(user_id,boss_stone,boss_integral,boss_battle_count) VALUES ('10001',100,10,2)")
    conn.execute("INSERT INTO boss_limit(user_id,integral) VALUES ('10001',50)")
    conn.execute("SELECT 1")
    conn.execute("INSERT INTO world_boss_state VALUES ('global',?,'old')", (json.dumps([OLD_BOSS]),))
    conn.commit()
    conn.close()
    mysql_client.connect(activity).close()
    return game, player, activity


def test_boss_facade_defers_battle_settlement_service_construction():
    from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as xiuxian_boss

    assert xiuxian_boss._world_boss_battle_settlement_service_instance is None


def settle(service, operation_id="op-1", settled=None, item=None, activities=None, killed=False, boss_index=0, stamina_cost=10):
    settled = settled or [{**OLD_BOSS, "气血": 800}]
    return service.settle(
        operation_id=operation_id,
        user_id="10001",
        expected_bosses=[OLD_BOSS],
        settled_bosses=settled,
        boss_index=boss_index,
        expected_stamina=100,
        stamina_cost=stamina_cost,
        expected_hp=2000,
        expected_mp=500,
        final_hp=600,
        final_mp=300,
        expected_exp=10000,
        exp_reward=200,
        expected_stone=2000,
        stone_reward=500,
        expected_daily_stone=100,
        expected_daily_integral=10,
        expected_total_integral=50,
        integral_reward=20,
        expected_battle_count=2,
        battle_limit=30,
        expected_checked_at="old-check",
        checked_at="new-check",
        item=item,
        max_goods_num=10,
        actual_damage=200,
        killed=killed,
        daily_period="2026-07-14",
        weekly_period="2026-W29",
        activity_bosses=activities,
    )


@pytest.mark.parametrize(
    "adapter_name,markdown_failure,expect_plain",
    [("OneBot V11", False, True), ("QQ", False, False), ("QQ", True, True)],
)
def test_uncertain_battle_reply_survives_onebot_and_qq_delivery(
    adapter_name, markdown_failure, expect_plain
):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils

    reply = "本次世界BOSS讨伐暂时无法确认结果，请查询当前状态后再重试。定位号：abc123"
    bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: adapter_name))
    event = SimpleNamespace()
    config = SimpleNamespace(
        markdown_status=True,
        markdown_id="",
        markdown_id2="template",
        markdown_button_status=False,
        message_optimization=False,
        at_sender=False,
        img=False,
    )
    send_plain = AsyncMock()
    send_markdown = AsyncMock(
        side_effect=RuntimeError("isolated markdown send failure") if markdown_failure else None
    )

    with patch.object(utils, "XiuConfig", return_value=config), \
            patch.object(utils, "is_group_event", return_value=True), \
            patch.object(utils, "_markdown_buttons_enabled", return_value=False), \
            patch.object(utils, "_allow_native_markdown", return_value=True), \
            patch.object(utils, "handle_send2", send_plain), \
            patch.object(utils, "handle_send_md_type", send_markdown):
        asyncio.run(utils.handle_send(bot, event, reply, md_type="世界BOSS"))

    if expect_plain:
        send_plain.assert_awaited_once_with(bot, event, reply)
    else:
        send_plain.assert_not_awaited()
    if adapter_name == "QQ":
        assert send_markdown.await_count == 1
        assert send_markdown.call_args.args[2] == reply
    else:
        send_markdown.assert_not_awaited()


def test_real_entry_uses_composite_service_without_segmented_side_paths():
    path = 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    with open(path, encoding="utf-8") as source_file:
        text = source_file.read()
    handler = text[text.index("async def battle_"):text.index("@boss_info.handle")]
    assert "boss_application.settle_compat(" in handler
    assert "Boss_fight(\n        user_id,\n        bossinfo,\n        type_in=1," in handler
    post_fight = handler[handler.index("result, victor, bossinfo_new, status_list"):]
    assert "boss_reward_service.grant(" not in post_fight
    assert "boss_battle_cost_service.consume(" not in handler
    assert "old_boss_info.save_boss(group_boss)" not in post_fight
    assert 'update_statistics_value(user_id, "讨伐世界BOSS")' not in post_fight
    assert 'record_task_progress(user_id, "boss")' not in post_fight
    assert "record_cooperative_boss_hit(" not in post_fight
