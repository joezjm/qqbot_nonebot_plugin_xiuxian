"""Keep legacy owner equality while seeking across INTEGER/TEXT affinities."""
from __future__ import annotations

from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.sect.directory_repository import SectDirectorySqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import (
    _create_sect_owner_numeric_index,
    run_core_migrations,
)


INDEX_NAME = "idx_user_xiuxian_user_id_numeric_v1"
OLD_DIRECTORY_SQL = (
    "WITH first_sects AS ("
    "SELECT MIN(rowid) AS first_rowid FROM sects GROUP BY sect_id) "
    "SELECT s.sect_id,s.sect_name,s.sect_scale,s.closed,s.join_open,"
    "(SELECT user_name FROM user_xiuxian WHERE user_id=s.sect_owner "
    "ORDER BY rowid ASC LIMIT 1) AS owner_name,"
    "(SELECT COUNT(*) FROM user_xiuxian WHERE sect_id=s.sect_id) AS member_count "
    "FROM first_sects f JOIN sects s ON s.rowid=f.first_rowid ORDER BY s.sect_id"
)


class SectOwnerNumericSeekTests(unittest.TestCase):
    def database(self, owner_affinity="INTEGER", *, indexed=True):
        self.assertIn(owner_affinity, ("INTEGER", "TEXT", ""))
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        database = Path(directory.name) / "sect.db"
        with mysql_client.connect(database) as connection:
            connection.execute(
                "SELECT 1"

            )
            connection.execute(
                "SELECT 1"

            )
            connection.execute("CREATE INDEX member_user ON user_xiuxian(user_id)")
            connection.execute("CREATE INDEX member_sect ON user_xiuxian(sect_id)")
        if indexed:
            with db_backend.transaction(database) as connection:
                _create_sect_owner_numeric_index(connection)
        return database

    def legacy_rows(self, database):
        with mysql_client.connect(database) as connection:
            connection.row_factory = mysql_client.Row
            return [dict(row) for row in connection.execute(OLD_DIRECTORY_SQL)]

    def assert_legacy_rows(self, database):
        self.assertEqual(
            self.legacy_rows(database),
            SectDirectorySqlRepository(database).list_join_display(),
        )


