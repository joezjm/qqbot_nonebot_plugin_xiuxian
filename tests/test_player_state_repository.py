from __future__ import annotations

from tests import mysql_client

from nonebot_plugin_xiuxian_2.features.player_state.application import PlayerStateApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def _database(path):
    with mysql_client.connect(path) as connection:
        connection.execute(
            "SELECT 1"

        )


