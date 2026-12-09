from __future__ import annotations

from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import require_exact_integer
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.patrol_repository import DongfuPatrolSqlRepository
from tests.dongfu_fixtures import install_operation_schema


@pytest.fixture
def patrol(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("DELETE FROM back")
        uow.execute("INSERT INTO user_xiuxian VALUES('u',100,1000000,'actor')")
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO back VALUES('u',21005,'dew','special',3,2,'old')")
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO dongfu_status VALUES('u',1,'2026-11-22',0,0,'preserved')")
    install_operation_schema(game)
    return game, player, DongfuPatrolSqlRepository(game, player)


def _apply(repo, *, day="2026-11-22", stone=120000, reward=(21005, "dew", 1)):
    return repo.patrol("same", "u", day, 8, 3, stone, reward, 99)


def _projection(game, player):
    result = []
    for path, tables in ((game, ("user_xiuxian", "back", "dongfu_patrol_operations")), (player, ("dongfu_status",))):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            result.extend(tuple(tuple(row.values()) for row in uow.query_all(f"SELECT * FROM {table}")) for table in tables)
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
    return result


FAULTS = (
    ("game", "BEFORE UPDATE ON user_xiuxian BEGIN SELECT RAISE(IGNORE); END", "player_write_rejected", "actor", False),
    ("game", "AFTER UPDATE ON user_xiuxian BEGIN UPDATE user_xiuxian SET user_stamina=99; END", "player_projection_mismatch", "actor", False),
    ("game", "AFTER UPDATE ON user_xiuxian BEGIN UPDATE user_xiuxian SET stone=0; END", "player_projection_mismatch", "actor", False),
    ("player", "BEFORE UPDATE ON dongfu_status BEGIN SELECT RAISE(IGNORE); END", "state_write_rejected", "patrol", False),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET patrol_guard=0; END", "state_projection_mismatch", "patrol", False),
    ("player", "AFTER UPDATE ON dongfu_status BEGIN UPDATE dongfu_status SET plant_slots='lost'; END", "state_projection_mismatch", "patrol", False),
    ("game", "BEFORE INSERT ON back BEGIN SELECT RAISE(IGNORE); END", "inventory_write_rejected", "item:21005", True),
    ("game", "BEFORE UPDATE ON back BEGIN SELECT RAISE(IGNORE); END", "inventory_write_rejected", "item:21005", False),
    ("game", "AFTER INSERT ON back BEGIN UPDATE back SET goods_num=99; END", "inventory_projection_mismatch", "item:21005", True),
    ("game", "AFTER UPDATE ON back BEGIN UPDATE back SET bind_num=99; END", "inventory_projection_mismatch", "item:21005", False),
    ("game", "BEFORE INSERT ON dongfu_patrol_operations BEGIN SELECT RAISE(IGNORE); END", "receipt_write_rejected", "receipt", False),
    ("game", "AFTER INSERT ON dongfu_patrol_operations BEGIN UPDATE dongfu_patrol_operations SET payload='changed'; END", "receipt_projection_mismatch", "receipt", False),
    ("game", "AFTER INSERT ON dongfu_patrol_operations BEGIN UPDATE dongfu_patrol_operations SET patrol_count=99; END", "receipt_projection_mismatch", "receipt", False),
    ("game", "AFTER INSERT ON dongfu_patrol_operations BEGIN UPDATE user_xiuxian SET user_stamina=99; END", "player_projection_mismatch", "actor", False),
    ("game", "AFTER INSERT ON dongfu_patrol_operations BEGIN UPDATE back SET bind_num=99; END", "inventory_projection_mismatch", "item:21005", False),
)


