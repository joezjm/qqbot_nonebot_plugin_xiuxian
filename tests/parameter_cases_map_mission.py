"""Real matcher coverage for the daily map mission lifecycle."""

import asyncio
import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch


def _setup(probe, *, mission_type="gather", target=1, progress=None, claimed=0, settlement="", date=None):
    from nonebot_plugin_xiuxian_2.features.map.migrations import (
        apply_map_mission_claim,
        apply_map_player_state_schema,
    )
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_map_mission_claim(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_map_player_state_schema(uow)

    fixed = datetime(2026, 11, 23, 12, 0, 0)
    clock = SimpleNamespace(now=lambda: fixed)
    mission_date = date or fixed.strftime("%Y-%m-%d")
    with patch.object(module, "runtime_clock", clock):
        module.map_application.save_mission(
            "900001",
            {
                "date": mission_date,
                "mission_type": mission_type,
                "target": target,
                "claimed": claimed,
                "settlement": settlement,
            },
        )
    progress_key = module.MAP_MISSION_CONFIG.get(mission_type, module.MAP_MISSION_CONFIG["gather"])["count_key"]
    daily = {
        "date": fixed.strftime("%Y-%m-%d"),
        "gather_count": 0,
        "combat_count": 0,
        "explore_count": 0,
        "fish_count": 0,
        "mine_count": 0,
    }
    daily[progress_key] = target if progress is None else progress
    module.map_application.save_daily_limit("900001", daily)
    return module, clock, progress_key


def _projection(probe, *, user_id="900001"):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "profile": probe.rows(game, "SELECT stone FROM user_xiuxian WHERE user_id=?", (user_id,)),
        "mission": probe.rows(
            player,
            "SELECT date,mission_type,target,claimed,settlement FROM map_mission WHERE user_id=?",
            (user_id,),
        ),
        "inventory": probe.rows(
            game,
            "SELECT goods_id,goods_num,bind_num FROM back WHERE user_id=? ORDER BY goods_id",
            (user_id,),
        ),
        "receipt": probe.rows(
            game,
            "SELECT operation_id,payload,stone,rewards FROM map_mission_claim_operations ORDER BY operation_id",
        ),
        "outbox": probe.rows(
            game,
            "SELECT event_id,payload_json FROM domain_outbox WHERE event_id LIKE 'map.mission.effects:%' ORDER BY event_id",
        ),
    }


def _integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    for path in (probe.context.paths.game_db, probe.context.paths.player_db):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"

