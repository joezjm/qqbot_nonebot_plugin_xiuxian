from __future__ import annotations

import asyncio
from tests import mysql_client

from nonebot_plugin_xiuxian_2.features.logs.message_recall_application import MessageRecallApplication
from nonebot_plugin_xiuxian_2.features.logs.message_recall_repository import MessageRecallRepository


def _message_database(path):
    with mysql_client.connect(path) as connection:
        connection.execute(
            "SELECT 1"

        )
        connection.executemany(
            "INSERT INTO messages VALUES(?,?,?,?,?)",
            [
                (1, "QQ", "group", "m1", "original one"),
                (2, "OneBot V11", "group", "m1", "original two"),
            ],
        )


class _Delivery:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    async def recall(self, bot, **kwargs):
        self.calls.append((bot, kwargs))
        if self.error:
            raise self.error
        return None


def _application(delivery, database):
    return MessageRecallApplication(delivery, MessageRecallRepository(database))


