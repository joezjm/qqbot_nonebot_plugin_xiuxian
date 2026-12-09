from __future__ import annotations

import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.accelerate_repository import DongfuAccelerateSqlRepository
from tests.dongfu_fixtures import install_operation_schema


@pytest.fixture
def accelerate(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    slots = [{"slot": 1, "seed_id": 21001, "fertilizer": 2,
              "plant_start": "2026-11-22 10:00:00", "plant_finish": "2026-11-22 14:00:00"}]
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO back VALUES('u',21005,3,2,'accelerator')")
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO dongfu_status VALUES('u',1,?,1,21001,?,?,'pending-harvest')",
                    (json.dumps(slots), slots[0]["plant_start"], slots[0]["plant_finish"]))
    install_operation_schema(game)
    return game, player, slots, DongfuAccelerateSqlRepository(game, player)


def _apply(repo, slots, *, now="2026-11-22 12:00:00", finish="2026-11-22 13:00:00", slot_no=1):
    return repo.accelerate("same", "u", json.dumps(slots), slot_no, 21005, now, finish)


def _projection(game, player):
    result = []
    for path, tables in ((game, ("back", "dongfu_accelerate_operations")), (player, ("dongfu_status",))):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            result.extend(tuple(tuple(row.values()) for row in uow.query_all(f"SELECT * FROM {table}"))
                          for table in tables)
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
    return result


FAULTS = (
    ("game", "BEFORE UPDATE ON back BEGIN SELECT RAISE(IGNORE); END", "inventory_write_rejected", "item:21005"),
    ("player", "BEFORE UPDATE ON dongfu_status BEGIN SELECT RAISE(IGNORE); END", "state_write_rejected", "plot:1"),
    ("game", "BEFORE INSERT ON dongfu_accelerate_operations BEGIN SELECT RAISE(IGNORE); END", "receipt_write_rejected", "receipt"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21005"),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET bind_num=99; END", "inventory_projection_mismatch", "item:21005"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_slots='[]'; END", "state_projection_mismatch", "plot:1"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_finish='lost'; END", "state_projection_mismatch", "plot:1"),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET harvest_settlement='lost'; END", "state_projection_mismatch", "plot:1"),
    ("game", "AFTER INSERT ON dongfu_accelerate_operations BEGIN UPDATE dongfu_accelerate_operations SET payload='changed'; END", "receipt_projection_mismatch", "receipt"),
    ("game", "AFTER INSERT ON dongfu_accelerate_operations BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21005"),
)


@pytest.mark.parametrize("finish,now,status", (
    ("2026-11-22 12:00:00.000000", "2026-11-22 12:00:00", "already_mature"),
    ("2026-11-22 12:00:00", "2026-11-22 12:00:00.000000", "already_mature"),
    ("2026-11-22 12:00:00.500000", "2026-11-22 12:00:00.500000", "already_mature"),
    ("2026-11-22 12:00:00.500001", "2026-11-22 12:00:00.500000", "accelerated"),
))
def test_maturity_compares_actual_time_instead_of_text(accelerate, finish, now, status):
    game, player, slots, repo = accelerate
    slots[0]["plant_finish"] = finish
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("UPDATE dongfu_status SET plant_slots=?,plant_finish=?", (json.dumps(slots), finish))
    before = _projection(game, player)
    assert _apply(repo, slots, now=now, finish=now).status == status
    if status == "already_mature":
        assert _projection(game, player) == before


