from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.fairyland_repository import SectFairylandSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_fairyland_upgrade


class SectFairylandRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES ('owner', 1, 0)")
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO sects VALUES (1, 'owner', 1, 1000, 2000)")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def migrate(self) -> None:
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            apply_sect_fairyland_upgrade(uow)

    def row(self) -> tuple[int, int, int]:
        with mysql_client.connect(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT sect_fairyland, sect_used_stone, sect_materials FROM sects WHERE sect_id=1"
                ).fetchone()
            )


if __name__ == "__main__":
    unittest.main()
