from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema, apply_boss_settlement
from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
from nonebot_plugin_xiuxian_2.features.boss.repository import BossPurchaseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

from tests.test_world_boss_battle_settlement import create_databases, settle


def _battle_snapshot(game, player):
    with mysql_client.connect(game) as connection:
        game_state = (
            connection.execute("SELECT * FROM user_xiuxian ORDER BY user_id").fetchall(),
            connection.execute("SELECT * FROM user_cd ORDER BY user_id").fetchall(),
            connection.execute("SELECT * FROM back ORDER BY user_id,goods_id").fetchall(),
            connection.execute("SELECT * FROM world_boss_battle_operations ORDER BY operation_id").fetchall(),
            connection.execute("SELECT * FROM isolated_effect ORDER BY value").fetchall(),
        )
    with mysql_client.connect(player) as connection:
        player_state = (
            connection.execute("SELECT * FROM boss ORDER BY user_id").fetchall(),
            connection.execute("SELECT * FROM boss_limit ORDER BY user_id").fetchall(),
            connection.execute("SELECT * FROM world_boss_state ORDER BY state_key").fetchall(),
            connection.execute('SELECT * FROM statistics ORDER BY user_id').fetchall(),
            connection.execute('SELECT * FROM xiuxian_tasks ORDER BY user_id').fetchall(),
            connection.execute("SELECT * FROM isolated_effect ORDER BY value").fetchall(),
        )
    return game_state, player_state


_SILENT_BATTLE_WRITE_FAULTS = [
    pytest.param(
        "daily",
        "player",
        "CREATE TRIGGER battle_fault BEFORE UPDATE OF boss_stone ON boss "
        "BEGIN INSERT INTO isolated_effect VALUES('daily'); SELECT RAISE(IGNORE); END",
        None,
        id="daily-allowance-ignore",
    ),
    pytest.param(
        "inventory",
        "game",
        "CREATE TRIGGER battle_fault BEFORE INSERT ON back "
        "BEGIN INSERT INTO isolated_effect VALUES('inventory'); SELECT RAISE(IGNORE); END",
        {"id": 9001, "name": "首领遗物", "type": "神物", "quantity": 1, "bind": True},
        id="inventory-ignore",
    ),
    pytest.param(
        "statistics",
        "player",
        "CREATE TRIGGER battle_fault BEFORE INSERT ON statistics "
        "BEGIN INSERT INTO isolated_effect VALUES('statistics'); SELECT RAISE(IGNORE); END",
        None,
        id="statistics-ignore",
    ),
    pytest.param(
        "tasks",
        "player",
        "CREATE TRIGGER battle_fault BEFORE INSERT ON xiuxian_tasks "
        "BEGIN INSERT INTO isolated_effect VALUES('tasks'); SELECT RAISE(IGNORE); END",
        None,
        id="task-progress-ignore",
    ),
    pytest.param(
        "stamina",
        "game",
        "CREATE TRIGGER battle_fault AFTER UPDATE OF user_stamina ON user_xiuxian "
        "BEGIN INSERT INTO isolated_effect VALUES('stamina'); "
        "UPDATE user_xiuxian SET user_stamina=89 WHERE user_id=NEW.user_id; END",
        None,
        id="player-state-rewrite",
    ),
    pytest.param(
        "state",
        "player",
        "CREATE TRIGGER battle_fault AFTER UPDATE OF bosses ON world_boss_state "
        "BEGIN INSERT INTO isolated_effect VALUES('state'); "
        "UPDATE world_boss_state SET bosses='[]' WHERE state_key=NEW.state_key; END",
        None,
        id="boss-session-rewrite",
    ),
    pytest.param(
        "receipt",
        "game",
        "CREATE TRIGGER battle_fault BEFORE INSERT ON world_boss_battle_operations "
        "BEGIN INSERT INTO isolated_effect VALUES('receipt'); SELECT RAISE(IGNORE); END",
        None,
        id="permanent-receipt-ignore",
    ),
]


def test_daily_limit_snapshot_is_read_only_and_defaults_missing_rows(tmp_path):
    game = tmp_path / "game.db"
    player = tmp_path / "player.db"
    with mysql_client.connect(player) as connection:
        connection.execute(
            "SELECT 1"
        )
        connection.execute("INSERT INTO boss(user_id,boss_integral,boss_stone,boss_battle_count) VALUES('existing',12,34,5)")

    application = BossApplication(game, player)
    missing = application.daily_limit_snapshot("missing")
    existing = application.daily_limit_snapshot("existing")

    assert (missing.battle_count, missing.integral, missing.stone) == (0, 0, 0)
    assert (existing.battle_count, existing.integral, existing.stone) == (5, 12, 34)
    with mysql_client.connect(player) as connection:
        assert connection.execute("SELECT COUNT(*) FROM boss").fetchone()[0] == 1


def test_daily_limit_snapshot_missing_database_and_schema_do_not_create_them(tmp_path):
    player = tmp_path / "missing-player.db"
    repository = BossPurchaseSqlRepository(tmp_path / "game.db", player)

    snapshot = repository.daily_limit_snapshot("u")
    assert (snapshot.battle_count, snapshot.integral, snapshot.stone) == (0, 0, 0)
    assert not player.exists()

    mysql_client.connect(player).close()
    snapshot = repository.daily_limit_snapshot("u")
    assert (snapshot.battle_count, snapshot.integral, snapshot.stone) == (0, 0, 0)
    with mysql_client.connect(player) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='boss'"
        ).fetchone()[0] == 0


def test_daily_limit_snapshot_tolerates_legacy_partial_columns(tmp_path):
    player = tmp_path / "player.db"
    with mysql_client.connect(player) as connection:
        connection.execute("SELECT 1")
        connection.execute("INSERT INTO boss(user_id,boss_stone) VALUES('u',34)")

    snapshot = BossPurchaseSqlRepository(tmp_path / "game.db", player).daily_limit_snapshot("u")

    assert (snapshot.battle_count, snapshot.integral, snapshot.stone) == (0, 0, 34)


