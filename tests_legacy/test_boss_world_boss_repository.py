from __future__ import annotations

import json
from tests import mysql_client

from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import (
    WorldBossDailyLimitResetSqlRepository,
    WorldBossManualSpawnSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


CONFIG = {
    "Boss名字": ["玄狼"],
    "Boss灵石": {"练气境": [100]},
    "Boss倍率": {},
}
BOSS = {
    "name": "玄狼",
    "jj": "练气境",
    "气血": 100,
    "总血量": 100,
    "真元": 20,
    "攻击": 10,
    "max_stone": 100,
    "stone": 100,
}


def _migrate(database):
    with DatabaseUnitOfWork(database) as uow:
        apply_boss_player_schema(uow)


def test_boss_player_migration_is_routed_only_to_player_database():
    from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

    migrations = build_migrations()
    game = {item.version for item in migrations_for_database(migrations, "game_db")}
    player = {item.version for item in migrations_for_database(migrations, "player_db")}
    assert "boss.004" not in game
    assert "boss.004" in player
