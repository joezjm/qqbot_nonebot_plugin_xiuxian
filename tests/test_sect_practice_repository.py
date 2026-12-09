from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sect.practice_repository import SectPracticeSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect


class SectPracticeRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.db"
        migrate_sect(self.database)
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES('user',1,3,1000,2,3,4)")
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO sects VALUES(1,'owner',5000,1000)")
        self.repository = SectPracticeSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT stone,atkpractice,hppractice,mppractice,sect_materials,sect_used_stone "
                    "FROM user_xiuxian JOIN sects USING(sect_id) WHERE user_id='user'"
                ).fetchone()
            )


if __name__ == "__main__":
    unittest.main()
