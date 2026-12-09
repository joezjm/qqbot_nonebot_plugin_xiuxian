from __future__ import annotations

import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.fertilize_repository import DongfuFertilizeSqlRepository
from tests.dongfu_fixtures import install_operation_schema


@pytest.fixture
def fertilize(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    slots = [{"slot": 1, "seed_id": 21001, "fertilizer": 0}]
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO back VALUES('u',21006,3,2,'fertilizer')")
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO dongfu_status VALUES('u',1,?,'pending-harvest')", (json.dumps(slots),))
    install_operation_schema(game)
    return game, player, slots, DongfuFertilizeSqlRepository(game, player)


def _projection(game, player):
    result = []
    for path, tables in ((game, ("back", "dongfu_fertilize_operations")), (player, ("dongfu_status",))):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            result.extend(tuple(tuple(row.values()) for row in uow.query_all(f"SELECT * FROM {table}"))
                          for table in tables)
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
    return result


FAULTS = (
    ("game", "BEFORE UPDATE ON back BEGIN SELECT RAISE(IGNORE); END", "inventory_write_rejected", "item:21006"),
    ("player", "BEFORE UPDATE ON dongfu_status BEGIN SELECT RAISE(IGNORE); END", "state_write_rejected", "plot:1"),
    ("game", "BEFORE INSERT ON dongfu_fertilize_operations BEGIN SELECT RAISE(IGNORE); END", "receipt_write_rejected", "receipt"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21006"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET bind_num=99; END", "inventory_projection_mismatch", "item:21006"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_slots='[]'; END", "state_projection_mismatch", "plot:1"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET harvest_settlement='lost'; END", "state_projection_mismatch", "plot:1"),
    ("game", "AFTER INSERT ON dongfu_fertilize_operations BEGIN UPDATE dongfu_fertilize_operations SET payload='changed'; END", "receipt_projection_mismatch", "receipt"),
    ("game", "AFTER INSERT ON dongfu_fertilize_operations BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21006"),
)


