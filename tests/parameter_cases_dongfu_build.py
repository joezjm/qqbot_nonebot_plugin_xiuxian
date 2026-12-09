"""Real command coverage for building a cave from the map feature."""


def _prepare(probe, *, stone=150_000_000):
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    data = module._load_map_data()
    realm, heaven, node = next(
        (realm, heaven, node)
        for realm, realm_data in data.items()
        if realm != "meta"
        for heaven, nodes in realm_data["heavens"].items()
        for node in nodes
        if node.get("type", "") not in module.FORBIDDEN_DONGFU_TYPES
    )
    probe.player(stone=stone)
    module.map_application.save_status("900001", realm, heaven, node["id"], [node["id"]])
    probe.seed(
        probe.context.paths.player_db,
        "INSERT INTO dongfu_status(user_id,built) VALUES('900001',0) "
        "ON CONFLICT(user_id) DO UPDATE SET built=0",
    )
    return module, {"realm": realm, "heaven": heaven, "node": node}


def _operation_id(number):
    return f"map-dongfu-build:900001:{number}"


def _projection(probe, number=973001):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    operation_id = _operation_id(number)
    return {
        "wallet": probe.rows(game, "SELECT stone FROM user_xiuxian WHERE user_id='900001'"),
        "position": probe.rows(player, "SELECT realm,heaven,node_id FROM map_status WHERE user_id='900001'"),
        "dongfu": probe.rows(
            player,
            "SELECT user_id,built,realm,heaven,node_id,node_name,node_type "
            "FROM dongfu_status WHERE user_id='900001'",
        ),
        "receipt": probe.rows(
            game,
            "SELECT operation_id,payload,stone FROM map_dongfu_build_operations "
            "WHERE operation_id=?",
            (operation_id,),
        ),
        "ledger": probe.rows(
            game,
            "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.build_dongfu'",
            (operation_id,),
        ),
    }


def _business(probe, number):
    projection = _projection(probe, number)
    return {key: value for key, value in projection.items() if key != "ledger"}

