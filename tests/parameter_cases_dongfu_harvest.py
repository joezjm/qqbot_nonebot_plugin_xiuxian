"""Real registered-command coverage for mature cave harvests."""

import json
from datetime import datetime
from unittest.mock import patch


def _database_projection(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    result = {}
    for database in (
        probe.context.paths.game_db,
        probe.context.paths.player_db,
        probe.context.paths.impart_db,
    ):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            tables = uow.query_all(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
            result[database.name] = {
                row["name"]: [
                    tuple(record.values())
                    for record in uow.query_all(
                        'SELECT * FROM "' + str(row["name"]).replace('"', '""') + '"'
                    )
                ]
                for row in tables
            }
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
    return result


def _seed(probe):
    from nonebot_plugin_xiuxian_2.compatibility.game_event_effects import LegacyGameEventEffects
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import empty_plant_slot
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    now = datetime(2026, 11, 21, 12)
    slots = [empty_plant_slot(index) for index in range(1, 4)]
    for index, finish in ((0, "2026-11-21 12:00:00"), (1, "2026-11-21 13:00:00")):
        slots[index].update(seed_id=21001, seed_name=module.SEED_CONFIG[21001]["name"],
                            plant_start="2026-11-21 10:00:00", plant_finish=finish)
    probe.seed(player, "INSERT INTO dongfu_status(user_id,built,plot_count,plant_slots,planting,"
               "plant_seed_id,plant_start,plant_finish,harvest_settlement) VALUES(?,1,3,?,1,21001,?,?, '') "
               "ON CONFLICT(user_id) DO UPDATE SET built=1,plot_count=3,plant_slots=excluded.plant_slots,"
               "planting=1,plant_seed_id=21001,plant_start=excluded.plant_start,"
               "plant_finish=excluded.plant_finish,harvest_settlement=''",
               ("900001", json.dumps(slots, ensure_ascii=False), slots[0]["plant_start"], slots[0]["plant_finish"]))
    item_id = next(item_id for item_id in module.HERB_LOW if module.items.get_data_by_item_id(item_id))
    item = module.items.get_data_by_item_id(item_id)
    probe.grant_item(item_id, quantity=10)
    effects = LegacyGameEventEffects(game, player, clock=probe.context.clock)
    module.configure_dongfu_application(DongfuApplication(game, player, game_event_effects=effects))
    return module, now, slots, item_id, item, effects


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "inventory": probe.rows(game, "SELECT * FROM back ORDER BY user_id,goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_harvest_operations ORDER BY operation_id"),
        "outbox": probe.rows(game, "SELECT * FROM domain_outbox ORDER BY event_id"),
    }


async def _command(probe, name, text, *, expect_abort=False, **kwargs):
    reply = await probe.command(name, text, allow_exception=True, **kwargs)
    call = probe.calls[-1]
    # The legacy parser tries microseconds before the supported whole-second format.
    # Its first ValueError is a normal format fallback, not a swallowed business error.
    for caught in call.get("caught_exceptions", []):
        assert caught["function"] == "_parse_dt", caught
        assert "ValueError: time data" in caught["traceback"] and "%Y-%m-%d %H:%M:%S.%f" in caught["traceback"], caught
    if expect_abort:
        traces = "\n".join(call["errors"])
        assert "IntegrityError: harvest refused" in traces and "Traceback" in traces, call
    else:
        assert call["errors"] == [], call
    return reply


