"""Real matcher coverage for cave expansion and its multi-database writes."""

import json

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe, *, count=3, stone=200_000_000, deeds=10, bound=0):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import canonical_plant_slots, empty_plant_slot
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    slots = [empty_plant_slot(index) for index in range(1, count + 1)]
    probe.seed(
        player,
        "INSERT INTO dongfu_status(user_id,built,node_name,node_type,plot_count,plant_slots,"
        "planting,plant_seed_id,plant_start,plant_finish) VALUES('900001',1,'诊断洞府','水域',?,?,0,0,'','') "
        "ON CONFLICT(user_id) DO UPDATE SET built=1,node_name='诊断洞府',node_type='水域',"
        "plot_count=excluded.plot_count,plant_slots=excluded.plant_slots,planting=0,"
        "plant_seed_id=0,plant_start='',plant_finish=''",
        (count, canonical_plant_slots(slots)),
    )
    probe.player(stone=stone)
    probe.seed(game, "DELETE FROM back WHERE user_id='900001' AND goods_id=?", (module.DONGFU_ITEM_DEED,))
    if deeds:
        probe.grant_item(module.DONGFU_ITEM_DEED, quantity=deeds)
        probe.seed(game, "UPDATE back SET bind_num=? WHERE user_id='900001' AND goods_id=?",
                   (bound, module.DONGFU_ITEM_DEED))
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "wallet": probe.rows(game, "SELECT stone FROM user_xiuxian WHERE user_id='900001'"),
        "deed": probe.rows(game, "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=21008"),
        "cave": probe.rows(player, "SELECT plot_count,plant_slots,planting,plant_seed_id,plant_start,plant_finish "
                                    "FROM dongfu_status WHERE user_id='900001'"),
        "receipt": probe.rows(game, "SELECT operation_id,user_id,previous_count,current_count,deed_cost,stone_cost "
                                    "FROM dongfu_expansion_operations ORDER BY operation_id"),
    }


async def _command(probe, text, *, number, actor="900001", expect_abort=False):
    reply = await probe.command("洞府扩建", text, number=number, actor=actor, allow_exception=True)
    call = probe.calls[-1]
    traces = "\n".join(call.get("errors", []))
    if expect_abort:
        assert "IntegrityError: expansion refused" in traces and "Traceback" in traces, call
        assert "定位号" in reply and "expansion refused" not in reply, reply
    return reply

