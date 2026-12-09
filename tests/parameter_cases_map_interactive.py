"""Real matcher cases for map gathering, fishing, and mining actions."""

from datetime import datetime
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

from tests.parameter_cases_map_explore_start import _integrity


ACTOR = "900001"
NOW = datetime(2026, 11, 22, 14, 0)


def _setup(probe, action_type="采集", wanted_node_type=None):
    from nonebot_plugin_xiuxian_2.features.map.migrations import (
        apply_map_interactive_player,
        apply_map_interactive_start,
        apply_map_resource_reward,
    )
    from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    probe.clear_cooldowns()
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_map_interactive_start(uow)
        apply_map_resource_reward(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_map_interactive_player(uow)

    data = module._load_map_data()
    node_type = wanted_node_type or next(
        node_type for node_type, config in module.NODE_ACTION_CONFIG.items()
        if config["cmd"] == action_type
    )
    realm, heaven, node = next(
        (realm, heaven, node)
        for realm in module._all_realms(data)
        for heaven in module._heaven_names(data, realm)
        for node in module._nodes(data, realm, heaven)
        if node["type"] == node_type
    )
    module.map_application.save_status(ACTOR, realm, heaven, node["id"], [node["id"]])
    module.map_application.save_daily_limit(ACTOR, {
        "date": "2026-11-22", "gather_count": 0, "combat_count": 0,
        "explore_count": 0, "resource_total_count": 0,
    })
    module.map_application.set_cooldown(ACTOR, "gather_cd_until", None)
    probe.player(user_stamina=100)
    return module, realm, heaven, node


def _command(probe, name, *, actor=ACTOR, number, allow_exception=False):
    probe.clear_cooldowns()
    return probe.command(name, actor=actor, number=number, allow_exception=allow_exception)


def _projection(probe, operation_id):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "stamina": probe.rows(game, "SELECT user_stamina FROM user_xiuxian WHERE user_id=?", (ACTOR,)),
        "active": probe.rows(player, "SELECT action_id,action_type,status,state_json,settlement_json,ready_at,expires_at,cooldown_seconds FROM map_interactive_actions WHERE user_id=?", (ACTOR,)),
        "cooldown": probe.rows(player, "SELECT gather_cd_until FROM map_cooldown WHERE user_id=?", (ACTOR,)),
        "start_receipt": probe.rows(game, "SELECT payload,result_status,stamina,action_json FROM map_interactive_start_operations WHERE operation_id=?", (operation_id,)),
        "ledger": probe.rows(game, "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.interactive_start'", (operation_id,)),
    }


def _seed_ready_action(
    probe, module, *, action_id, success, settlement="", action_type="采集",
    node_type="灵林", pool_key="herb_low", ready_ts="2026-11-22 13:59:01",
    expire_ts="2026-11-22 14:01:00",
):
    action = {
        "action_id": action_id, "action": action_type, "node_name": "诊断节点",
        "node_type": node_type, "pool_key": pool_key,
        "start_ts": "2026-11-22 13:59:00", "ready_ts": ready_ts,
        "expire_ts": expire_ts, "wait_sec": 1,
        "cost": 3, "cooldown_sec": 22, "success": success,
    }
    state = json.dumps(action, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    probe.seed(
        probe.context.paths.player_db,
        "INSERT INTO map_interactive_actions(user_id,action_id,action_type,status,state_json,settlement_json,ready_at,expires_at,cooldown_seconds,updated_at) "
        "VALUES(?,?,?,'active',?,?,?,?,?,?)",
        (ACTOR, action_id, action_type, state, settlement,
         ready_ts, expire_ts, 22, "2026-11-22 13:59:00"),
    )
    return action

