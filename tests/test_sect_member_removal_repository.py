import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend


class SectMemberRemovalRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.database = Path(self.tempdir.name) / "member-removal.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("DROP TRIGGER removal_receipt_ignore")
            conn.execute("INSERT INTO sects VALUES(1,'测试宗')")
            conn.execute("DROP TRIGGER removal_receipt_ignore")
            conn.executemany("INSERT INTO user_xiuxian VALUES(?,?,?,?,?)", [("owner", 1, 0, "宗主", 0), ("member", 1, 5, "成员", 88)])
            conn.execute("DROP TRIGGER removal_receipt_ignore")
        self.repository = SectRenameSqlRepository(self.database)

    def tearDown(self):
        self.tempdir.cleanup()

    def _member(self):
        with db_backend.connection(self.database) as conn:
            return tuple(conn.execute("SELECT sect_id,sect_position,sect_contribution FROM user_xiuxian WHERE user_id='member'").fetchone())

    def _receipts(self):
        with db_backend.connection(self.database) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM sect_member_removal_operations").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
