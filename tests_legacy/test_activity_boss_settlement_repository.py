from __future__ import annotations

from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.features.activity.boss_settlement_repository import ActivityBossSettlementSqlRepository


def _database(tmp_path, *, inventory: int | None = None):
    database = tmp_path / "game.db"
    with mysql_client.connect(database) as conn:
        if inventory is not None:
            conn.execute(
                "INSERT INTO activity_item_inventory VALUES('boss','u','firework',?,'')",
                (inventory,),
            )
    return database


def _coop(repo, operation_id="coop-1", *, expected_hp=1000, damage=250):
    return repo.settle_cooperative(
        operation_id=operation_id,
        user_id="u",
        activity_key="boss",
        expected_hp=expected_hp,
        expected_max_hp=1000,
        expected_fight_count=0,
        daily_limit=3,
        fixed_damage=damage,
        fight_date="2026-10-06",
        timestamp="2026-10-06 10:00:00",
        milestones=({"key": "p80", "hp_percent": 80},),
    )


def test_cooperative_settlement_is_atomic_and_replayable(tmp_path):
    database = _database(tmp_path)
    repo = ActivityBossSettlementSqlRepository(database)

    result = _coop(repo)
    assert (result.status, result.damage, result.hp_left, result.fight_count) == (
        "applied",
        250,
        750,
        1,
    )
    assert _coop(repo).status == "duplicate"
    assert _coop(repo, damage=251).status == "operation_conflict"

    with mysql_client.connect(database) as conn:
        assert conn.execute("SELECT total_damage FROM activity_boss_damage").fetchone()[0] == 250
        assert conn.execute("SELECT COUNT(*) FROM activity_boss_fight_log").fetchone()[0] == 1
        assert conn.execute("SELECT milestone_key FROM activity_boss_milestone").fetchone()[0] == "p80"


def test_cooperative_path_does_not_require_item_inventory_table(tmp_path):
    database = _database(tmp_path)
    with mysql_client.connect(database) as conn:
        conn.execute("SELECT 1")

    result = _coop(ActivityBossSettlementSqlRepository(database))
    assert result.status == "applied"


def test_settlement_normalizes_a_changed_configured_max_hp_in_transaction(tmp_path):
    database = _database(tmp_path)
    with mysql_client.connect(database) as conn:
        conn.execute(
            "UPDATE activity_boss_state SET hp_left=250,max_hp=500 WHERE activity_key='boss'"
        )

    repo = ActivityBossSettlementSqlRepository(database)
    result = repo.settle_cooperative(
        operation_id="scaled-1",
        user_id="u",
        activity_key="boss",
        expected_hp=500,
        expected_max_hp=1000,
        expected_fight_count=0,
        daily_limit=3,
        fixed_damage=100,
        fight_date="2026-10-06",
        timestamp="2026-10-06 10:00:00",
    )
    assert (result.status, result.hp_left, result.max_hp) == ("applied", 400, 1000)
