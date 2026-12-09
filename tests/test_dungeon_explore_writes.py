from __future__ import annotations

from tests import mysql_client
from types import SimpleNamespace

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.dungeon.application import DungeonApplication
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


@pytest.fixture
def exploration(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with DatabaseUnitOfWork(game, immediate=True) as uow:
        migrations.apply_dungeon_explore(uow)
        migrations.apply_dungeon_explore_resolution_intent(uow)
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES('u',80,30,100,1000),('v',60,20,200,800)")
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_cd VALUES('u',0),('v',0)")
        uow.execute("SELECT 1"
)
    with DatabaseUnitOfWork(player, immediate=True) as uow:
        uow.execute("SELECT 1"

)
        uow.execute("INSERT INTO player_dungeon_status VALUES('u','d','D','not_started',0,3,'2026-11-20',1,'reset')")
        uow.execute("SELECT 1")
        status = uow.query_one("SELECT * FROM player_dungeon_status WHERE user_id='u'")
        status.pop("user_id")
    plan = {"expected_status": status, "team": None, "members": [{"user_id": "u",
            "expected": {"hp": 80, "mp": 30, "stone": 100, "exp": 1000, "cd_type": 0},
            "final_hp": 55, "final_mp": 12, "stone_delta": 7, "exp_delta": 9,
            "items": [{"id": 9, "name": "reward", "type": "item", "amount": 1, "expected_num": 0, "expected_bind_num": 0}]}],
            "advance": True, "complete": False, "response": {"message": "settled", "battle_messages": []}}
    app = DungeonApplication(game, player)
    return SimpleNamespace(game=game, player=player, app=app, plan=plan)


def snapshot(fixture):
    result = []
    for database in (fixture.game, fixture.player):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            result.append({row["name"]: uow.query_all('SELECT * FROM "' + row["name"] + '"')
                           for row in uow.query_all("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")})
            assert uow.query_one("PRAGMA integrity_check") == {"integrity_check": "ok"}
    return result


def execute(database, sql):
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute(sql)


def prepare(fixture):
    assert fixture.app.prepare_intent(operation_id="op", user_id="u", intent={"seed": "fixed"})["phase"] == "intent"
    assert fixture.app.prepare_resolution(operation_id="op", user_id="u", plan=fixture.plan)["phase"] == "prepared"


SETTLEMENT_FAULTS = [
    ("game", "BEFORE UPDATE ON user_xiuxian", "NEW.user_id='u'", "SELECT RAISE(IGNORE)", "resources_write_rejected", "u"),
    ("game", "AFTER UPDATE ON user_xiuxian", "NEW.user_id='u'", "UPDATE user_xiuxian SET hp=1 WHERE user_id=NEW.user_id", "resources_projection_mismatch", "u"),
    ("game", "BEFORE INSERT ON back", "1", "SELECT RAISE(IGNORE)", "inventory_write_rejected", "u:9"),
    ("game", "AFTER INSERT ON back", "1", "UPDATE back SET bind_num=0 WHERE user_id=NEW.user_id", "inventory_projection_mismatch", "u:9"),
    ("player", "BEFORE UPDATE ON player_dungeon_status", "1", "SELECT RAISE(IGNORE)", "progress_write_rejected", "u"),
    ("player", "AFTER UPDATE ON player_dungeon_status", "1", "UPDATE player_dungeon_status SET dungeon_name='changed' WHERE user_id=NEW.user_id", "progress_projection_mismatch", "u"),
    ("game", "BEFORE UPDATE ON dungeon_explore_operations", "NEW.phase='completed'", "SELECT RAISE(IGNORE)", "receipt_write_rejected", "u"),
    ("game", "AFTER UPDATE ON dungeon_explore_operations", "NEW.phase='completed'", "UPDATE dungeon_explore_operations SET prepared_json='{}' WHERE operation_id=NEW.operation_id", "receipt_projection_mismatch", "u"),
    ("game", "AFTER UPDATE ON dungeon_explore_operations", "NEW.phase='completed'", "UPDATE user_xiuxian SET stone=0 WHERE user_id='u'", "resources_projection_mismatch", "u"),
    ("game", "AFTER UPDATE ON dungeon_explore_operations", "NEW.phase='completed'", "UPDATE back SET goods_num=0,bind_num=0 WHERE user_id='u'", "inventory_projection_mismatch", "u:9"),
    ("player", "AFTER UPDATE ON player_dungeon_status", "1", "UPDATE player_dungeon_status SET total_layers=99 WHERE user_id=NEW.user_id", "progress_projection_mismatch", "u"),
]


