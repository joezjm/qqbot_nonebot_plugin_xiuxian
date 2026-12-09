from __future__ import annotations

from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.pet.application import PetApplication
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_hatch
from nonebot_plugin_xiuxian_2.features.pet.repository import PetHatchSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database


def _prepare_databases(root: Path, *, hatch_schema: bool) -> tuple[Path, Path]:
    game = root / "game.sqlite3"
    player = root / "player.sqlite3"
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES('u', 100)")
        if hatch_schema:
            apply_pet_hatch(uow)
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute("INSERT INTO player_pet VALUES('u', '', 0, 0, NULL)")
        uow.execute(
            "SELECT 1"


        )
    return game, player


def _pet() -> dict[str, object]:
    return {"uid": "pet-1", "pet_id": "1", "stars": 1, "exp": 0, "total_exp": 0, "skill": {}}


def test_pet_hatch_migration_is_game_db_only() -> None:
    migrations = build_migrations()
    routed = {
        key: {migration.version for migration in migrations_for_database(migrations, key)}
        for key in ("game_db", "player_db", "trade_db")
    }
    assert "pet.002" in routed["game_db"]
    assert "pet.002" not in routed["player_db"]
    assert "pet.002" not in routed["trade_db"]


def test_pet_egg_handler_uses_application_hatch() -> None:
    source = Path('nonebot_plugin_xiuxian_2/features/pet/presentation/pet_commands.py').read_text(encoding="utf-8")
    start = source.index("@pet_egg.handle")
    handler = source[start : source.index("@pet_set_active.handle", start)]
    assert "pet_application.hatch(" in handler
    assert "_pet_hatch_service().hatch(" not in handler
