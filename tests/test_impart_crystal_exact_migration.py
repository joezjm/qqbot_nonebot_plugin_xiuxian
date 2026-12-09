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

    def test_integer_scientific_text_and_integral_real_migrate_exactly(self):
        cases = (
            ("INTEGER", 2**63 - 1, str(2**63 - 1)),
            ("TEXT", "1.234e5", "123400"),
            ("REAL", 12345.0, "12345"),
            ("TEXT", str(10**45 + 123), str(10**45 + 123)),
        )
        for declaration, value, expected in cases:
            with self.subTest(declaration=declaration, value_type=type(value).__name__):
                temp, database = self._migrate(declaration, value)
                try:
                    with DatabaseUnitOfWork(database, read_only=True) as uow:
                        row = uow.query_one("SELECT * FROM xiuxian_impart WHERE user_id='actor'")
                        self.assertEqual(row["stone_num_exact"], expected)
                        self.assertEqual(row["stone_num_precision_state"], "exact")
                        self.assertEqual(crystal_balance(row), int(expected))
                finally:
                    temp.cleanup()

    def test_ambiguous_large_or_fractional_real_is_marked_unrecoverable(self):
        cases = (
            (float(2**53 + 2), "precision_lost_real"),
            (float(2**53), "precision_lost_real"),
            (float(-(2**53)), "precision_lost_real"),
            (12.5, "invalid_numeric_value"),
        )
        for value, expected_state in cases:
            with self.subTest(value=value):
                temp, database = self._migrate("REAL", value)
                try:
                    with DatabaseUnitOfWork(database, read_only=True) as uow:
                        row = uow.query_one("SELECT * FROM xiuxian_impart WHERE user_id='actor'")
                        self.assertIsNone(row["stone_num_exact"])
                        self.assertEqual(row["stone_num_precision_state"], expected_state)
                        self.assertEqual(row["stone_num"], value)
                finally:
                    temp.cleanup()


if __name__ == "__main__":
    unittest.main()
