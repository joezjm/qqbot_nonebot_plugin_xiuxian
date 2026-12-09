from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_explore_player_schema
from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonSessionSqlRepository
from nonebot_plugin_xiuxian_2.features.dungeon.reset_repository import DungeonResetSqlRepository
from tests.test_db_backend import db_backend


class DungeonExploreSchemaBoundaryTests(unittest.TestCase):


    def test_explore_player_migration_routes_to_player_database(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

        catalog = build_migrations()
        game = {item.version for item in migrations_for_database(catalog, "game_db")}
        player = {item.version for item in migrations_for_database(catalog, "player_db")}
        self.assertIn("dungeon.007", player)
        self.assertNotIn("dungeon.007", game)

    def test_resolution_intent_migration_is_game_owned_and_legacy_checksum_stays_stable(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

        catalog = build_migrations()
        game_migrations = migrations_for_database(catalog, "game_db")
        player_migrations = migrations_for_database(catalog, "player_db")
        game_versions = {item.version for item in game_migrations}
        player_versions = {item.version for item in player_migrations}

        self.assertIn("dungeon.008", game_versions)
        self.assertNotIn("dungeon.008", player_versions)

        legacy = next(item for item in catalog if item.version == "dungeon.004")
        self.assertEqual(
            legacy.checksum,
            "dee3dab604ac54c3f303e3e46f9ab7a394eb132f441b747b26a8ea1ea9ba4af2",
        )


if __name__ == "__main__":
    unittest.main()
