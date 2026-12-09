from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.info.profile_application import PlayerProfileApplication
from nonebot_plugin_xiuxian_2.features.info import profile_repository
from nonebot_plugin_xiuxian_2.features.info.profile_repository import (
    MAX_USER_SEARCH_QUERY_CHARS,
    MAX_USER_SEARCH_RESULTS,
    PlayerProfileSqlRepository,
)


class PlayerProfileReadTest(unittest.TestCase):


    def test_empty_display_profiles_do_not_open_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing" / "game.db"
            with patch.object(profile_repository, "DatabaseUnitOfWork") as unit_of_work:
                self.assertEqual(
                    PlayerProfileApplication(database).get_user_display_profiles_by_ids([None, ""]),
                    {},
                )
            unit_of_work.assert_not_called()
            self.assertFalse(database.parent.exists())


    def test_search_rejects_overlong_query_without_opening_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing" / "game.db"
            with self.assertRaises(ValueError):
                PlayerProfileSqlRepository(database).search_users("x" * (MAX_USER_SEARCH_QUERY_CHARS + 1))
            self.assertFalse(database.exists())
            self.assertFalse(database.parent.exists())

    def test_search_missing_database_or_schema_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing" / "game.db"
            self.assertEqual(PlayerProfileSqlRepository(database).search_users("u"), [])
            self.assertFalse(database.exists())
            self.assertFalse(database.parent.exists())

            schema_database = Path(directory) / "schema.db"
            mysql_client.connect(schema_database).close()
            self.assertEqual(PlayerProfileSqlRepository(schema_database).search_users("u"), [])


if __name__ == "__main__":
    unittest.main()
