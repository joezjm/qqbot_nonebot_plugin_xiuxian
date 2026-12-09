"""Registered `我的位置` reads and status initialization through isolated SQLite."""

import json
from tests import mysql_client
from unittest.mock import patch

from tests.parameter_cases_map_help import _database_projection


def _seed_status(probe, *, realm, heaven, node_id, visited=None, actor="900001"):
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as module

    module.map_application.save_status(actor, realm, heaven, node_id, visited or [node_id])


def _position(probe, actor="900001"):
    return probe.rows(
        probe.context.paths.player_db,
        "SELECT realm,heaven,node_id,visited_nodes FROM map_status WHERE user_id=?",
        (actor,),
    )


def _choice(*, realm, heaven, node):
    remaining = iter((realm, heaven, node))

    def choose(options):
        selected = next(remaining)
        assert selected in options, (selected, options)
        return selected

    return choose

