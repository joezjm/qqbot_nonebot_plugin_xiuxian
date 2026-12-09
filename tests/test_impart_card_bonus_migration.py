from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, Migration, MigrationRunner
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_base_schema, apply_impart_card_bonus_recalculation


class ImpartCardBonusMigrationTests(unittest.TestCase):

    def test_migration_is_routed_only_to_impart_database(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

        migrations = build_migrations()
        for database_key in ("game_db", "player_db", "trade_db", "impart_db"):
            versions = {
                migration.version
                for migration in migrations_for_database(migrations, database_key)
            }
            self.assertEqual("impart.013" in versions, database_key == "impart_db")


if __name__ == "__main__":
    unittest.main()
