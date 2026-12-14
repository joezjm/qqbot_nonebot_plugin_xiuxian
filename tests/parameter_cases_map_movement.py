"""Map movement through registered OneBot commands and isolated legacy engine."""

import json


def _setup(probe):
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    data = module._load_map_data()
    realm, heaven, source, target = next(
        (realm, heaven, left, right)
        for realm in module._all_realms(data)
        for heaven in module._heaven_names(data, realm)
        for left, right in zip(module._nodes(data, realm, heaven), module._nodes(data, realm, heaven)[1:])
        if left["type"] not in module.TRAVEL_NODE_TYPES
        and right["type"] in module.TRAVEL_NODE_TYPES
        and module._find_node_by_name(data, right["name"]) == (realm, heaven, right)
        and len(module._heaven_names(data, realm)) > 1
    )
    module.map_application.save_status("900001", realm, heaven, source["id"], [source["id"]])
    return module, data, realm, heaven, source, target


def _travel_location(data):
    return next(
        (realm, heaven, node)
        for realm in data
        if realm != "meta"
        for heaven, nodes in data[realm]["heavens"].items()
        for node in nodes
        if node["type"] in {"交通", "渡口", "驿站"}
    )


def _projection(probe, number, actor="900001"):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    operation = f"map-move:{number}:{actor}"
    return {
        "stamina": probe.rows(game, "SELECT user_stamina FROM user_xiuxian WHERE user_id=?", (actor,)),
        "position": probe.rows(player, "SELECT realm,heaven,node_id,visited_nodes FROM map_status WHERE user_id=?", (actor,)),
        "receipt": probe.rows(game, "SELECT payload,stamina FROM map_movement_operations WHERE operation_id=?", (operation,)),
        "ledger": probe.rows(game, "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.move'", (operation,)),
    }


def _applied(probe, number, before, destination, cost):
    result = _projection(probe, number)
    remaining = before["stamina"][0][0] - cost
    assert result["stamina"] == [(remaining,)], result
    realm, heaven, node, visited = result["position"][0]
    assert (realm, heaven, node) == destination, result
    expected_visited = json.loads(before["position"][0][3])
    if node not in expected_visited:
        expected_visited.append(node)
    assert json.loads(visited) == expected_visited, result
    payload, receipt_stamina = result["receipt"][0]
    assert json.loads(payload) == [
        "900001",
        dict(zip(("realm", "heaven", "node_id"), before["position"][0][:3])),
        dict(zip(("realm", "heaven", "node_id"), destination)),
        before["stamina"][0][0],
        cost,
    ], result
    assert receipt_stamina == remaining and result["ledger"] == [("applied",)], result
    return result


def _integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    for path in (probe.context.paths.game_db, probe.context.paths.player_db):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"

