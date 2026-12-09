"""Real planting commands, receipts and inventory in isolated databases."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe, *, quantity=3, bound=2, terrain="矿脉", array_level=0):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import empty_plant_slot
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    slots = [empty_plant_slot(index) for index in range(1, 4)]
    probe.seed(player, "INSERT INTO dongfu_status(user_id,built,plot_count,node_type,array_level,plant_slots,"
               "planting,plant_seed_id,plant_start,plant_finish) VALUES(?,1,3,?,?,?,0,0,'','') "
               "ON CONFLICT(user_id) DO UPDATE SET built=1,plot_count=3,node_type=excluded.node_type,"
               "array_level=excluded.array_level,plant_slots=excluded.plant_slots,planting=0,"
               "plant_seed_id=0,plant_start='',plant_finish=''",
               ("900001", terrain, array_level, json.dumps(slots, ensure_ascii=False)))
    probe.grant_item(21001, quantity=quantity)
    probe.seed(game, "UPDATE back SET bind_num=? WHERE user_id='900001' AND goods_id=21001", (bound,))
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module, slots


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "inventory": probe.rows(game, "SELECT * FROM back ORDER BY user_id,goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_plant_operations ORDER BY operation_id"),
    }


async def _command(probe, text, *, now=None, abort=False, **kwargs):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    now = now or datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
    with patch.object(module.runtime_clock, "now", return_value=now):
        reply = await probe.command("洞府种植", text, allow_exception=True, **kwargs)
    call = probe.calls[-1]
    for caught in call.get("caught_exceptions", []):
        assert caught["function"] == "_parse_dt", caught
        assert "ValueError: time data" in caught["traceback"] and "%Y-%m-%d %H:%M:%S.%f" in caught["traceback"], caught
    if abort:
        traces = "\n".join(call["errors"])
        assert "IntegrityError: planting refused" in traces and "Traceback" in traces, call
    else:
        assert call["errors"] == [], call
    return reply


def _assert_success(probe, slots, *, slot_no=1, minutes=60, inventory=(2, 1)):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    slots[slot_no - 1].update(seed_id=21001, seed_name=module.SEED_CONFIG[21001]["name"],
                              plant_start="2026-11-22 12:00:00",
                              plant_finish=f"2026-11-22 {(12 + minutes // 60):02d}:{minutes % 60:02d}:00", fertilizer=0)
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    state = probe.rows(player, "SELECT plant_slots,planting,plant_seed_id,plant_start,plant_finish "
                       "FROM dongfu_status WHERE user_id='900001'")[0]
    assert json.loads(state[0]) == slots
    active = next(slot for slot in slots if slot["seed_id"])
    assert state[1:] == (1, active["seed_id"], active["plant_start"], active["plant_finish"])
    assert probe.rows(game, "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=21001") == [inventory]
    assert probe.rows(game, "SELECT payload FROM dongfu_plant_operations") == [(f"900001|{slot_no}|21001",)]
    _database_projection(probe)

