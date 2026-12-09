import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.owner_transfer_repository import SectOwnerTransferSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

class SectOwnerTransferRepositoryTests(unittest.TestCase):
    def _database(self, temp):
        db = Path(temp) / 'sect.db'
        migrate_sect(db)
        with db_backend.transaction(db) as c:
            c.execute("SELECT 1")
            c.execute("INSERT INTO user_xiuxian VALUES('owner',1,0,'宗主')")
            c.execute("INSERT INTO user_xiuxian VALUES('target',1,2,'长老')")
            c.execute("SELECT 1")
            c.execute("INSERT INTO sects VALUES(1,'owner','青云')")
        return db

    def _state(self, db):
        with db_backend.connection(db) as c:
            return (
                tuple(c.execute("SELECT sect_owner FROM sects WHERE sect_id=1").fetchone()),
                [tuple(row) for row in c.execute("SELECT user_id,sect_position FROM user_xiuxian ORDER BY user_id").fetchall()],
                c.execute("SELECT COUNT(*) FROM sect_operations").fetchone()[0],
            )


