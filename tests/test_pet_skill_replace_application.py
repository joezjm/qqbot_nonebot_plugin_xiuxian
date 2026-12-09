from __future__ import annotations

from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.application import PetApplication
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_skill_replace
from nonebot_plugin_xiuxian_2.features.pet.repository import PetSkillReplaceSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


def _prepare_player(root: Path, *, operation_schema: bool) -> Path:
    database = root / "player.sqlite3"
    with DatabaseUnitOfWork(database) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute("INSERT INTO player_pet_item VALUES('u', 'pet-1', 'old', 0)")
        if operation_schema:
            apply_pet_skill_replace(uow)
    return database


def test_pet_skill_replace_migration_is_player_db_only() -> None:
    migrations = build_migrations()
    routed = {
        key: {migration.version for migration in migrations_for_database(migrations, key)}
        for key in ("game_db", "player_db", "trade_db")
    }
    assert "pet.003" in routed["player_db"]
    assert "pet.003" not in routed["game_db"]
    assert "pet.003" not in routed["trade_db"]


def test_pet_replace_handler_uses_feature_application() -> None:
    source = Path('nonebot_plugin_xiuxian_2/features/pet/presentation/pet_commands.py').read_text(encoding="utf-8")
    start = source.index("@pet_replace_skill.handle")
    handler = source[start : source.index("@pet_keep_skill.handle", start)]
    assert "pet_application.skill_replace(" in handler
    assert "_pet_skill_replace_service().replace(" not in handler
