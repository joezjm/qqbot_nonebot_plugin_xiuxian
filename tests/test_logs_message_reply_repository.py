from __future__ import annotations

from datetime import datetime
from tests import mysql_client

from nonebot_plugin_xiuxian_2.features.logs.message_reply_repository import MessageReplyRepository


NOW = datetime(2026, 10, 8, 12, 0, 0)


def _database(path, rows=()):
    with mysql_client.connect(path) as connection:
        connection.execute(
            "SELECT 1"


        )
        connection.executemany(
            "INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)",
            rows,
        )


def _row(
    row_id,
    *,
    scene="group",
    message_id=None,
    reference_id="",
    group_id="g1",
    user_id="u1",
    created_at="2026-10-08 11:59:00",
    reply_used_count=0,
    adapter="QQ",
    direction="recv",
):
    return (
        row_id,
        adapter,
        direction,
        scene,
        message_id,
        reference_id,
        group_id,
        user_id,
        reply_used_count,
        created_at,
    )


