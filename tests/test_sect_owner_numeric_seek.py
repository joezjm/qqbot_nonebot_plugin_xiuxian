"""Keep legacy owner equality while seeking across INTEGER/TEXT affinities."""
from __future__ import annotations

from pathlib import Path
import re

from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.sect import directory_repository
from nonebot_plugin_xiuxian_2.features.sect.directory_repository import SectDirectorySqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import (
    _create_sect_owner_numeric_index,
    run_core_migrations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite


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


class _RecordingUnitOfWork:
    """A unit of work that only records the statements it is asked to run."""

    captured: list[str] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def query_all(self, sql, params=None):
        self.captured.append(sql)
        return []


class SectDirectoryMysqlRowidTests(unittest.TestCase):
    def setUp(self) -> None:
        _RecordingUnitOfWork.captured = []

    def test_join_display_sql_stays_valid_for_mysql(self) -> None:
        captured = _RecordingUnitOfWork.captured

        with patch.object(directory_repository, "DatabaseUnitOfWork", _RecordingUnitOfWork):
            SectDirectorySqlRepository(":memory:").list_join_display()

        mysql_sql, _ = rewrite(captured[0])
        self.assertIsNone(
            re.search(r"\browid\b", mysql_sql, re.IGNORECASE),
            "这条查询同时读取 sects 和 user_xiuxian，rewrite_rowid 不会改写它；MySQL 没有叫 rowid 的列",
        )
        self.assertIn("MIN(sect_id) AS first_rowid", mysql_sql)

    def test_owner_name_is_a_joined_column(self) -> None:
        # With the pure-Python connector a text value returned by a scalar subquery
        # arrives as bytes, and the list shows b'...' for every owner name.
        with patch.object(directory_repository, "DatabaseUnitOfWork", _RecordingUnitOfWork):
            SectDirectorySqlRepository(":memory:").list_join_display()
        sql = _RecordingUnitOfWork.captured[0]
        self.assertIn("u.user_name AS owner_name", sql)
        self.assertNotIn("(SELECT user_name", sql)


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


