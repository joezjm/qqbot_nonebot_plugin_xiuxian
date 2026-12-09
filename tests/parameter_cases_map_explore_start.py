"""Real matcher coverage for starting map exploration."""

import json


def _setup(probe, actor="900001", *, initialize=True):
    from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_explore_start
    from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    probe.clear_cooldowns()
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_map_explore_start(uow)
    data = module._load_map_data()
    realm, heaven, node = next(
        (realm, heaven, node)
        for realm in module._all_realms(data)
        for heaven in module._heaven_names(data, realm)
        for node in module._nodes(data, realm, heaven)
        if node["type"] in module.EXPLORE_NODE_TYPES
    )
    module.map_application.save_status(actor, realm, heaven, node["id"], [node["id"]])
    if initialize:
        module.map_application.save_explore_status(actor, _idle_status())
        module.map_application.save_daily_limit(actor, {
            "date": module._today_str(), "gather_count": 0, "combat_count": 0,
            "explore_count": 0, "resource_total_count": 0,
        })
        module.map_application.set_cooldown(actor, "explore_start_cd_until", None)
    return module, data, realm, heaven, node


async def _command(probe, *args, **kwargs):
    probe.clear_cooldowns()
    return await probe.command(*args, **kwargs)


def _idle_status():
    return {
        "running": 0, "node_type": "", "node_name": "", "start_time": "",
        "duration_min": 0, "settlement": "", "max_duration_min": 0, "interval_min": 0,
    }


def _operation(number, actor="900001"):
    return f"map-explore-start:{actor}:{number}"


def _projection(probe, number, actor="900001"):
    game, player, operation = probe.context.paths.game_db, probe.context.paths.player_db, _operation(number, actor)
    return {
        "stamina": probe.rows(game, "SELECT user_stamina FROM user_xiuxian WHERE user_id=?", (actor,)),
        "position": probe.rows(player, "SELECT realm,heaven,node_id,visited_nodes FROM map_status WHERE user_id=?", (actor,)),
        "status": probe.rows(player, "SELECT running,node_type,node_name,start_time,duration_min,settlement,max_duration_min,interval_min FROM map_explore_status WHERE user_id=?", (actor,)),
        "daily": probe.rows(player, "SELECT date,explore_count,resource_total_count FROM map_daily_limit WHERE user_id=?", (actor,)),
        "cooldown": probe.rows(player, "SELECT explore_start_cd_until FROM map_cooldown WHERE user_id=?", (actor,)),
        "receipt": probe.rows(game, "SELECT payload,stamina FROM map_explore_start_operations WHERE operation_id=?", (operation,)),
        "ledger": probe.rows(game, "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.explore_start'", (operation,)),
    }


def _integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    for path in (probe.context.paths.game_db, probe.context.paths.player_db):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"

