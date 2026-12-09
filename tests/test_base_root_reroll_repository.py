from __future__ import annotations
from pathlib import Path
import pytest
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_root_reroll_operations
from nonebot_plugin_xiuxian_2.features.base.root_reroll_repository import BaseRootRerollSqlRepository
@pytest.fixture
def root_reroll_db(tmp_path: Path) -> Path:
    database = tmp_path / "game.sqlite3"
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        pass
        uow.execute(
            "INSERT INTO user_xiuxian VALUES('u','旧根','木灵根',0,'练气一层',123,100,100)"
        )
        apply_base_root_reroll_operations(uow)
    return database
def _snapshot(*, stone: int = 100) -> dict[str, object]:
    return {
        "root": "旧根",
        "root_type": "木灵根",
        "root_level": 0,
        "level": "练气一层",
        "exp": 123,
        "power": 100,
        "stone": stone,
    }
def test_root_reroll_migration_is_game_only() -> None:
    migrations = build_migrations()
    game = {item.version for item in migrations_for_database(migrations, "game_db")}
    player = {item.version for item in migrations_for_database(migrations, "player_db")}
    assert "base.008" in game
    assert "base.008" not in player