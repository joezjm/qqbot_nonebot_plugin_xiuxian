from __future__ import annotations

import asyncio
from pathlib import Path

from nonebot_plugin_xiuxian_2.bootstrap import build_runtime_context
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.paths import configure_paths, get_paths
from nonebot_plugin_xiuxian_2.plugin import (
    build_lifecycle,
    build_migrations,
    migrations_for_database,
)
from tests.bootstrap import copy_static_data


def test_blackhouse_migration_is_in_the_game_only_startup_catalog():
    migrations = build_migrations()
    for key in ("game_db", "player_db", "trade_db", "impart_db", "message_db"):
        versions = [item.version for item in migrations_for_database(migrations, key)]
        assert versions.count("legacy.admin.007") == (1 if key == "game_db" else 0)


