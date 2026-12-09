from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.sect_info_repository import SectInfoSqlRepository


class SectInfoRepositoryTests(unittest.TestCase):
    def _numeric_fixture(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        database = Path(directory.name) / "sect.db"
        with mysql_client.connect(database) as connection:
            # No affinity: preserve each historical storage representation.
            connection.execute(
                "SELECT 1"

            )
            connection.execute("INSERT INTO sects VALUES(1,'fixture-sect',0,0,0)")
        return database, SectInfoSqlRepository(database)


if __name__ == "__main__":
    unittest.main()
