from __future__ import annotations

import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.world_events.application import DemonClaimApplication
from nonebot_plugin_xiuxian_2.features.world_events.migrations import (
    apply_world_events_claim,
    apply_world_events_claim_statistics,
    apply_world_events_player,
)
from nonebot_plugin_xiuxian_2.features.world_events.repository import WorldEventClaimSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


def prepare_databases(tmp_path):
    game = tmp_path / "game.db"
    player = tmp_path / "player.db"
    with DatabaseUnitOfWork(game, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES('u',10,20)")
        uow.execute(
            "SELECT 1"


        )
        apply_world_events_claim(uow)
        OperationLedger().ensure_schema(uow)
    with DatabaseUnitOfWork(player, immediate=True) as uow:
        apply_world_events_player(uow)
        apply_world_events_claim_statistics(uow)
        uow.execute(
            "INSERT INTO world_event_state(user_id,event_id,claimed) VALUES(?,?,?)",
            ("global", "event-1", "{}"),
        )
    return game, player


def claim_kwargs(operation_id="claim-1", **changes):
    values = {
        "operation_id": operation_id,
        "event_key": "global",
        "event_id": "event-1",
        "user_id": "u",
        "expected_claimed": {},
        "stone": 100,
        "exp": 200,
        "items": ({"id": 7, "name": "灵签", "type": "特殊物品", "amount": 2},),
        "max_goods_num": 20,
    }
    return values | changes


def read_state(game, player):
    with mysql_client.connect(game) as conn:
        balance = conn.execute("SELECT stone,exp FROM user_xiuxian WHERE user_id='u'").fetchone()
        item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=7").fetchone()
        operations = conn.execute("SELECT COUNT(*) FROM demon_claim_operations").fetchone()[0]
    with mysql_client.connect(player) as conn:
        claimed = json.loads(conn.execute("SELECT claimed FROM world_event_state WHERE user_id='global'").fetchone()[0])
        stat = conn.execute('SELECT "魔修入侵领奖" FROM statistics WHERE user_id=\'u\'').fetchone()
    return balance, item, operations, claimed, stat[0] if stat else None


