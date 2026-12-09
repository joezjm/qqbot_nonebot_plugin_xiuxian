from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend


class SectRenameRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.db = Path(self.t.name) / "s.db"
        with db_backend.transaction(self.db) as connection:
            connection.execute(
                "SELECT 1"
            )
            connection.execute("INSERT INTO user_xiuxian VALUES('owner',1,0)")
            connection.execute(
                "SELECT 1"
            )
            connection.execute("INSERT INTO sects VALUES(1,'旧宗','owner',1000)")
            connection.execute(
                "SELECT 1"
            )
            connection.execute("INSERT INTO back VALUES('owner',1999,2,1)")
            connection.execute(
                "SELECT 1"
            )
        self.repository = SectRenameSqlRepository(self.db)

    def tearDown(self):
        self.t.cleanup()

    def snapshot(self):
        with db_backend.connection(self.db) as connection:
            return (
                tuple(connection.execute(
                    "SELECT sect_name,sect_used_stone FROM sects WHERE sect_id=1"
                ).fetchone()),
                tuple(connection.execute(
                    "SELECT goods_num,bind_num FROM back WHERE user_id='owner' AND goods_id=1999"
                ).fetchone()),
                connection.execute("SELECT COUNT(*) FROM sect_rename_operations").fetchone()[0],
            )


if __name__ == "__main__":
    unittest.main()
