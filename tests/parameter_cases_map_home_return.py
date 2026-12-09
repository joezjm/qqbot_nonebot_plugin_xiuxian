"""Real matcher coverage for returning to a player's cave."""

import json


def _prepare(probe, actor="900001", *, built=1, realm="仙界", heaven="九重天", node="home"):
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    module.map_application.save_status(actor, "凡界", "一重天", "outside", ["outside"])
    probe.seed(
        player,
        "INSERT INTO dongfu_status(user_id,built,realm,heaven,node_id,node_name) "
        "VALUES(?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET built=excluded.built,"
        "realm=excluded.realm,heaven=excluded.heaven,node_id=excluded.node_id,"
        "node_name=excluded.node_name",
        (actor, built, realm, heaven, node, "云宫"),
    )
    return module, game, player


def _projection(probe, number, actor="900001"):
    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    operation_id = f"map-home:{number}:{actor}"
    return {
        "position": probe.rows(
            player,
            "SELECT realm,heaven,node_id,visited_nodes FROM map_status WHERE user_id=?",
            (actor,),
        ),
        "receipt": probe.rows(
            player,
            "SELECT operation_id,payload,result_status,realm,heaven,node_id,node_name "
            "FROM map_home_return_operations WHERE operation_id=?",
            (operation_id,),
        ),
        "ledger": probe.rows(
            game,
            "SELECT status FROM operation_ledger "
            "WHERE operation_id=? AND action='map.return_home'",
            (operation_id,),
        ),
    }


def _assert_integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    for database in (probe.context.paths.game_db, probe.context.paths.player_db):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            result = uow.query_one("PRAGMA integrity_check")
            assert result["integrity_check"] == "ok", (database, result)

