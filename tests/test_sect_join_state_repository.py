import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.join_state_repository import SectJoinStateSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

class SectJoinStateRepositoryTests(unittest.TestCase):

    def _database(self, join_open: int):
        temp = tempfile.TemporaryDirectory()
        db = Path(temp.name) / "sect.sqlite3"
        migrate_sect(db)
        with db_backend.transaction(db) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO sects VALUES (1, 'owner', '青云', ?, 0)", (join_open,))
            conn.execute("INSERT INTO user_xiuxian VALUES ('owner', 1, 0)")
        return temp, db


