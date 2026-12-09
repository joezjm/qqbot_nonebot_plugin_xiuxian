"""Real matcher contracts for cave fertilizer consumption and recovery."""

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe, *, fertilizer=0, quantity=3, bound=2):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import empty_plant_slot
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    slots = [empty_plant_slot(index) for index in range(1, 4)]
    slots[0].update(seed_id=21001, seed_name=module.SEED_CONFIG[21001]["name"],
                    plant_start="2026-11-22 10:00:00", plant_finish="2026-11-22 13:00:00",
                    fertilizer=fertilizer)
    slots[1].update(slots[0], slot=2, fertilizer=0)
    probe.seed(player, "INSERT INTO dongfu_status(user_id,built,plot_count,plant_slots,planting,"
               "plant_seed_id,plant_start,plant_finish) VALUES(?,1,3,?,1,21001,?,?) "
               "ON CONFLICT(user_id) DO UPDATE SET built=1,plot_count=3,plant_slots=excluded.plant_slots,"
               "planting=1,plant_seed_id=21001,plant_start=excluded.plant_start,plant_finish=excluded.plant_finish",
               ("900001", json.dumps(slots, ensure_ascii=False), slots[0]["plant_start"], slots[0]["plant_finish"]))
    probe.grant_item(module.DONGFU_ITEM_FERTILIZER, quantity=quantity)
    probe.seed(game, "UPDATE back SET bind_num=? WHERE user_id=? AND goods_id=?",
               (bound, "900001", module.DONGFU_ITEM_FERTILIZER))
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module, slots


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "inventory": probe.rows(game, "SELECT * FROM back ORDER BY user_id,goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_fertilize_operations ORDER BY operation_id"),
    }


async def _command(probe, text, *, abort=False, **kwargs):
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    with patch.object(module.runtime_clock, "now", return_value=datetime(2026, 11, 22, 12, tzinfo=timezone.utc)):
        reply = await probe.command("洞府施肥", text, allow_exception=True, **kwargs)
    call = probe.calls[-1]
    for caught in call.get("caught_exceptions", []):
        assert caught["function"] == "_parse_dt", caught
        assert "ValueError: time data" in caught["traceback"] and "%Y-%m-%d %H:%M:%S.%f" in caught["traceback"], caught
    if abort:
        traces = "\n".join(call["errors"])
        assert "IntegrityError: fertilizer refused" in traces and "Traceback" in traces, call
    else:
        assert call["errors"] == [], call
    return reply

