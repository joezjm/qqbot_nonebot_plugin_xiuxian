"""Connection helpers of the MySQL storage backend.

The helpers talk to the MySQL instance named by ``XIUXIAN_MYSQL_USER`` and
``XIUXIAN_MYSQL_SOCKET`` (or ``XIUXIAN_MYSQL_HOST``).  Every database test owns a
``t_`` schema and drops it afterwards.
"""

from __future__ import annotations

from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import MySQLNotConfigured, schema_prefix

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import MySQLNotConfigured

MYSQL_CONFIGURED = bool(
    os.environ.get("XIUXIAN_MYSQL_USER")
    and (os.environ.get("XIUXIAN_MYSQL_SOCKET") or os.environ.get("XIUXIAN_MYSQL_HOST"))
)


class BackendSelectionTests(unittest.TestCase):
    def test_backend_is_always_mysql(self) -> None:
        with patch.dict(os.environ, {"XIUXIAN_DB_BACKEND": "sqlite"}):
            self.assertEqual(db_backend.get_database_backend(), "mysql")
            self.assertEqual(db_backend.get_active_database_backend(), "mysql")

    def test_logical_database_name_maps_to_a_mysql_schema(self) -> None:
        self.assertEqual(db_backend.schema_name("xiuxian.db"), schema_prefix() + "game_data")
        self.assertEqual(db_backend.schema_name(Path("/tmp/xiuxian.db")), schema_prefix() + "game_data")

    def test_missing_configuration_is_reported_not_replaced_by_a_file_database(self) -> None:
        cleared = {
            key: ""
            for key in (
                "XIUXIAN_MYSQL_USER",
                "XIUXIAN_MYSQL_SOCKET",
                "XIUXIAN_MYSQL_HOST",
                "XIUXIAN_MYSQL_CONFIG",
            )
        }
        with patch.dict(os.environ, cleared):
            with self.assertRaises(MySQLNotConfigured) as caught:
                db_backend.initialize_backend()
        self.assertIn("XIUXIAN_MYSQL_USER", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
