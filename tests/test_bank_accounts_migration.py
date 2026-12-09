from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from nonebot_plugin_xiuxian_2.features.bank.migrations import (
    apply_bank_accounts,
    apply_bank_legacy_accounts_exact,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
class BankAccountsMigrationTests(unittest.TestCase):
    def test_new_bank_tables_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "game.db"
            with DatabaseUnitOfWork(database) as uow:
                apply_bank_accounts(uow)
            with DatabaseUnitOfWork(database) as uow:
                apply_bank_accounts(uow)
            connection = mysql_client.connect(database)
            names = {row[0] for row in connection.execute("select name from sqlite_master where type='table'")}
            self.assertTrue({"bank_accounts", "bank_account_operations"}.issubset(names))
            connection.close()
    def setUpMigration(self, directory: str):
        root = Path(directory)
        game = root / "game.db"
        player = root / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            apply_bank_accounts(uow)
        return game, player
    def test_legacy_backfill_is_registered_for_game_db_only(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
        migrations = build_migrations()
        self.assertIn(
            "bank.003",
            {migration.version for migration in migrations_for_database(migrations, "game_db")},
        )
        self.assertNotIn(
            "bank.003",
            {migration.version for migration in migrations_for_database(migrations, "player_db")},
        )
if __name__ == "__main__":
    unittest.main()