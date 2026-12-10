from __future__ import annotations

import tempfile
import unittest
from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.legacy_state import crystal_balance
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_exact_crystal_balances


class ImpartCrystalExactMigrationTests(unittest.TestCase):
    def test_exact_storage_migrations_follow_database_ownership(self):
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

        migrations = build_migrations()
        game = {m.version for m in migrations_for_database(migrations, "game_db")}
        impart = {m.version for m in migrations_for_database(migrations, "impart_db")}
        self.assertIn("impart.010", game)
        self.assertNotIn("impart.011", game)
        self.assertIn("impart.011", impart)
        self.assertNotIn("impart.010", impart)

    def _migrate(self, declaration: str, value):
        temp = tempfile.TemporaryDirectory()
        database = Path(temp.name) / "impart.db"
        with DatabaseUnitOfWork(database) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.execute(
                "INSERT INTO xiuxian_impart(user_id,stone_num) VALUES(?,?)",
                ("actor", value),
            )
            apply_impart_exact_crystal_balances(uow)
        return temp, database


if __name__ == "__main__":
    unittest.main()
