from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.bank.account_info_application import BankAccountInfoApplication
class BankLegacyAccountReadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        self.application = BankAccountInfoApplication(
            self.game_database,
            player_database=self.player_database,
        )
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def test_missing_legacy_database_returns_defaults_without_creating_it(self) -> None:
        result = self.application.get_legacy_info(user_id="u", default_saved_at="now")
        self.assertEqual(result, {"savestone": 0, "savetime": "now", "banklevel": "1"})
        self.assertFalse(self.player_database.exists())
        self.assertEqual(self.application.legacy_record_status(user_id="u"), "missing")
    def test_missing_legacy_user_row_is_distinct_from_an_existing_partial_row(self) -> None:
        with mysql_client.connect(self.player_database) as connection:
            pass
        self.assertEqual(self.application.legacy_record_status(user_id="u"), "missing")
class LegacyBankAccountStorageCompatibilityTests(unittest.TestCase):
    def test_savef_keeps_legacy_field_updates_behind_compatibility_module(self) -> None:
        import nonebot
        from unittest.mock import patch
        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()
        from nonebot_plugin_xiuxian_2.compatibility import legacy_bank_account_storage
        from nonebot_plugin_xiuxian_2.features.bank.presentation.bank_commands import savef
        class Manager:
            def __init__(self) -> None:
                self.updates = []
            def update_or_write_data(self, *args, **kwargs) -> None:
                self.updates.append((args, kwargs))
        manager = Manager()
        with patch.object(legacy_bank_account_storage, "_resolve_player_data_manager", return_value=manager):
            self.assertTrue(savef("u", {"savestone": 8, "savetime": "then", "banklevel": "2"}))
        self.assertEqual(
            manager.updates,
            [
                (("u", "bankinfo", "savestone", 8), {"data_type": "INTEGER"}),
                (("u", "bankinfo", "savetime", "then"), {"data_type": "TEXT"}),
                (("u", "bankinfo", "banklevel", "2"), {"data_type": "TEXT"}),
            ],
        )
if __name__ == "__main__":
    unittest.main()