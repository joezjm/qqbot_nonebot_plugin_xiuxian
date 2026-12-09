from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class DufangBetPayoutMigrationTests(unittest.TestCase):
    def test_bet_payout_migration_is_game_only(self):
        migrations = build_migrations()
        game_versions = {item.version for item in migrations_for_database(migrations, "game_db")}
        player_versions = {item.version for item in migrations_for_database(migrations, "player_db")}
        self.assertIn("legacy.dufang.004", game_versions)
        self.assertNotIn("legacy.dufang.004", player_versions)
        self.assertIn("legacy.dufang.005", game_versions)
        self.assertNotIn("legacy.dufang.005", player_versions)
        self.assertIn("legacy.dufang.006", player_versions)
        self.assertNotIn("legacy.dufang.006", game_versions)
        self.assertIn("legacy.dufang.007", player_versions)
        self.assertNotIn("legacy.dufang.007", game_versions)


if __name__ == "__main__":
    unittest.main()
