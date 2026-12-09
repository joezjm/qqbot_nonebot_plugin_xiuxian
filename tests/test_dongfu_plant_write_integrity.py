from __future__ import annotations

import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.plant_repository import DongfuPlantSqlRepository
from tests.dongfu_fixtures import install_operation_schema


@pytest.fixture
def planting(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    slots = [{"slot": 1, "seed_id": 0, "seed_name": "", "plant_start": "", "plant_finish": "", "fertilizer": 0}]
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO back VALUES('u',21001,3,2,'seed')")
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO dongfu_status VALUES('u',1,?,0,0,'','','harvest-history')", (json.dumps(slots),))
    install_operation_schema(game)
    return game, player, slots, DongfuPlantSqlRepository(game, player)


def _apply(repo, slots):
    return repo.plant("same", "u", json.dumps(slots), 1, 21001, "seed", "2026-11-22 12:00:00", "2026-11-22 13:00:00")


def _projection(game, player):
    result = []
    for path, tables in ((game, ("back", "dongfu_plant_operations")), (player, ("dongfu_status",))):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            result.extend(tuple(tuple(row.values()) for row in uow.query_all(f"SELECT * FROM {table}"))
                          for table in tables)
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
    return result


FAULTS = (
    ("game", "BEFORE UPDATE ON back BEGIN SELECT RAISE(IGNORE); END", "inventory_write_rejected", "item:21001"),
    ("player", "BEFORE UPDATE ON dongfu_status BEGIN SELECT RAISE(IGNORE); END", "state_write_rejected", "plot:1"),
    ("game", "BEFORE INSERT ON dongfu_plant_operations BEGIN SELECT RAISE(IGNORE); END", "receipt_write_rejected", "receipt"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21001"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET bind_num=99; END", "inventory_projection_mismatch", "item:21001"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_slots='[]'; END", "state_projection_mismatch", "plot:1"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_finish='lost'; END", "state_projection_mismatch", "plot:1"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET harvest_settlement='lost'; END", "state_projection_mismatch", "plot:1"),
    ("game", "AFTER INSERT ON dongfu_plant_operations BEGIN UPDATE dongfu_plant_operations SET payload='changed'; END", "receipt_projection_mismatch", "receipt"),
    ("game", "AFTER INSERT ON dongfu_plant_operations BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21001"),
)


