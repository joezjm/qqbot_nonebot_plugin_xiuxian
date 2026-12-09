"""Real matcher coverage for map node combat lifecycle."""

from __future__ import annotations


def _setup(probe, actor="900001"):
    from nonebot_plugin_xiuxian_2.features.combat_settlement.migrations import (
        apply_combat_settlement_operations,
    )
    from nonebot_plugin_xiuxian_2.features.map.migrations import (
        apply_map_combat_plan,
        apply_map_combat_player,
        apply_map_combat_start,
        apply_map_player_state_schema,
    )
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    probe.clear_cooldowns()
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_map_combat_start(uow)
        apply_combat_settlement_operations(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_map_player_state_schema(uow)
        apply_map_combat_player(uow)
        apply_map_combat_plan(uow)

    data = module._load_map_data()
    realm, heaven, node = next(
        (realm, heaven, node)
        for realm in module._all_realms(data)
        for heaven in module._heaven_names(data, realm)
        for node in module._nodes(data, realm, heaven)
        if node["type"] in module.COMBAT_NODE_TYPES
    )
    module.map_application.save_status(actor, realm, heaven, node["id"], [node["id"]])
    module.map_application.save_daily_limit(actor, {
        "date": module._today_str(), "gather_count": 0, "combat_count": 0,
        "explore_count": 0, "resource_total_count": 0,
    })
    module.map_application.set_cooldown(actor, "combat_cd_until", None)
    return module, realm, heaven, node


def _projection(probe, actor="900001", operation_id="map-combat-start:974901:900001"):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "profile": probe.rows(
            game,
            "SELECT user_stamina,stone FROM user_xiuxian WHERE user_id=?",
            (actor,),
        ),
        "position": probe.rows(
            player,
            "SELECT realm,heaven,node_id FROM map_status WHERE user_id=?",
            (actor,),
        ),
        "daily": probe.rows(
            player,
            "SELECT date,combat_count,resource_total_count FROM map_daily_limit WHERE user_id=?",
            (actor,),
        ),
        "cooldown": probe.rows(
            player,
            "SELECT combat_cd_until FROM map_cooldown WHERE user_id=?",
            (actor,),
        ),
        "snapshot": probe.rows(
            player,
            "SELECT snapshot FROM map_combat_settlement WHERE user_id=?",
            (actor,),
        ),
        "start_receipt": probe.rows(
            game,
            "SELECT result_status,stamina,task_json FROM map_combat_start_operations WHERE operation_id=?",
            (operation_id,),
        ),
        "plan_receipt": probe.rows(
            player,
            "SELECT task_id,snapshot FROM map_combat_plan_operations WHERE operation_id=?",
            ("map-combat-plan:" + operation_id,),
        ),
        "settlement_receipt": probe.rows(
            game,
            "SELECT stone,rewards FROM map_combat_settlement_operations WHERE operation_id=?",
            ("map-combat-settle:" + operation_id,),
        ),
    }


async def _invoke(probe, module, command, number, *, actor="900001", fixed=None,
                  reward_items=(), stone=7, victor="群友赢了", allow_exception=False):
    import random
    from datetime import datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    fixed = fixed or datetime(2026, 11, 22, 21, 0, 0)
    battle = AsyncMock(
        return_value=([{"data": {"content": "隔离战斗结果", "name": "系统", "uin": 900000}}],
                      victor, {"群友": {"剩余气血": 1}})
    )
    reward_text = ["灵石x7", *(f"{item['name']}x{item['amount']}" for item in reward_items)]
    probe.clear_cooldowns()
    with (
        patch.object(module, "runtime_clock", SimpleNamespace(now=lambda: fixed)),
        patch.object(module, "runtime_random", random.Random(174)),
        patch.object(module.map_application, "combat_battle", battle),
        patch.object(module.map_reward_resolver, "roll_rewards", return_value=(reward_text, stone, list(reward_items))),
        patch.object(module.map_reward_resolver, "roll_skill_equip_drop", return_value=("", None)),
        patch.object(module.map_reward_resolver, "roll_dongfu_material", return_value=([], 0, [])),
    ):
        reply = await probe.command(
            command, command, actor=actor, number=number, allow_exception=allow_exception
        )
    return reply, battle


def _combat_item(module, amount=2):
    definition = module.Items().get_data_by_item_id(21001)
    assert definition, "diagnostic combat item 21001 is missing"
    return {"id": 21001, "name": definition["name"], "type": definition["type"], "amount": amount}


def _seed_planned(probe, module, number, *, actor="900001", item=None, stone=7,
                  fixed=None):
    import json
    from datetime import datetime

    fixed = fixed or datetime(2026, 11, 22, 21, 0, 0)
    date = fixed.date().isoformat()
    daily = {
        "date": date, "gather_count": 0, "combat_count": 0,
        "explore_count": 0, "resource_total_count": 0,
    }
    module.map_application.save_daily_limit(actor, daily)
    module.map_application.set_cooldown(actor, "combat_cd_until", None)
    probe.player(actor, user_stamina=100, stone=1000000, hp=1000, exp=100000)
    item = item or _combat_item(module)
    task_id = f"map-combat-start:pending-{number}:{actor}"
    plan = {
        "task_id": task_id, "status": "planned",
        "started_at": fixed.strftime("%Y-%m-%d %H:%M:%S"),
        "cooldown_until": fixed.strftime("%Y-%m-%d %H:%M:%S"),
        "daily": daily, "decay": 1.0,
        "enemy": {"name": "守关石傀", "气血": 1000, "攻击": 200},
        "node_name": "飞鹤试武台", "node_type": "试炼",
        "items": [item], "rewards": [f"{item['name']}x{item['amount']}", f"灵石x{stone}"],
        "stone": stone, "title": "战而胜之", "won": True,
    }
    snapshot = json.dumps(plan, ensure_ascii=False, sort_keys=True)
    probe.seed(
        probe.context.paths.player_db,
        "INSERT INTO map_combat_settlement(user_id,snapshot) VALUES(?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET snapshot=excluded.snapshot",
        (actor, snapshot),
    )
    return task_id, snapshot, daily, item


def _install_fault(probe, database, name, table, event, condition, mode, rewrite=""):
    if mode == "ignore":
        action = "SELECT RAISE(IGNORE);"
        timing = "BEFORE"
    elif mode == "abort":
        action = f"SELECT RAISE(ABORT, 'forced map combat {name}');"
        timing = "BEFORE"
    else:
        action = rewrite
        timing = "AFTER"
    probe.seed(
        database,
        f"CREATE TRIGGER {name} {timing} {event} ON {table} "
        f"WHEN {condition} BEGIN {action} END",
    )

