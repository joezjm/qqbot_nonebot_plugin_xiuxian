"""Real cave acceleration commands against isolated migrated databases."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe, *, quantity=3, bound=2, finish="2026-11-22 14:00:00", terrain="矿脉"):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import empty_plant_slot
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    slots = [empty_plant_slot(index) for index in range(1, 4)]
    slots[0].update(seed_id=21001, seed_name=module.SEED_CONFIG[21001]["name"],
                    plant_start="2026-11-22 10:00:00", plant_finish=finish)
    slots[1].update(slots[0], slot=2)
    probe.seed(player, "INSERT INTO dongfu_status(user_id,built,plot_count,node_type,plant_slots,planting,"
               "plant_seed_id,plant_start,plant_finish) VALUES(?,1,3,?,?,1,21001,?,?) "
               "ON CONFLICT(user_id) DO UPDATE SET built=1,plot_count=3,node_type=excluded.node_type,"
               "plant_slots=excluded.plant_slots,planting=1,plant_seed_id=21001,"
               "plant_start=excluded.plant_start,plant_finish=excluded.plant_finish",
               ("900001", terrain, json.dumps(slots, ensure_ascii=False), slots[0]["plant_start"], finish))
    probe.grant_item(module.DONGFU_ITEM_ACCELERATE, quantity=quantity)
    probe.seed(game, "UPDATE back SET bind_num=? WHERE user_id=? AND goods_id=?",
               (bound, "900001", module.DONGFU_ITEM_ACCELERATE))
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module, slots


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "inventory": probe.rows(game, "SELECT * FROM back ORDER BY user_id,goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_accelerate_operations ORDER BY operation_id"),
    }


async def _command(probe, text, *, now=None, abort=False, **kwargs):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    now = now or datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
    with patch.object(module.runtime_clock, "now", return_value=now):
        reply = await probe.command("洞府催熟", text, allow_exception=True, **kwargs)
    call = probe.calls[-1]
    for caught in call.get("caught_exceptions", []):
        assert caught["function"] == "_parse_dt", caught
        assert "ValueError: time data" in caught["traceback"] and "%Y-%m-%d %H:%M:%S.%f" in caught["traceback"], caught
    if abort:
        traces = "\n".join(call["errors"])
        assert "IntegrityError: acceleration refused" in traces and "Traceback" in traces, call
    else:
        assert call["errors"] == [], call
    return reply


def _assert_success(probe, slots, *, slot_no=1, finish="2026-11-22 13:00:00", inventory=(2, 1)):
    slots[slot_no - 1]["plant_finish"] = finish
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    state = probe.rows(player, "SELECT plant_slots,planting,plant_seed_id,plant_start,plant_finish "
                       "FROM dongfu_status WHERE user_id='900001'")[0]
    assert json.loads(state[0]) == slots
    assert state[1:] == (1, 21001, slots[0]["plant_start"], slots[0]["plant_finish"])
    assert probe.rows(game, "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=21005") == [inventory]
    assert probe.rows(game, "SELECT payload FROM dongfu_accelerate_operations") == [(f"900001|{slot_no}|21005",)]
    _database_projection(probe)

