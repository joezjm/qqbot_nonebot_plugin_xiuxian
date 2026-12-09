"""Count pending applications without dropping expiry or lifecycle semantics."""
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

from tests.test_mentor_application_lifecycle import MentorApplicationService, db_backend


class MentorPendingCountTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "player.db"
        self.service = MentorApplicationService(self.database)
        with db_backend.transaction(self.database) as conn:
            self.service._ensure_schema(conn)
            conn.executemany(
                "INSERT INTO mentor_applications VALUES(%s,%s,%s,%s,%s,%s,%s)",
                [("live", "m", "a", "pending", 1, 101, None),
                 ("edge", "m", "b", "pending", 2, 100, None),
                 ("other-expired", "other", "c", "pending", 3, 99, None),
                 ("other-live", "other", "d", "pending", 4, 200, None),
                 ("accepted", "m", "e", "accepted", 5, 1, 7),
                 ("rejected", "m", "f", "rejected", 6, 1, 8)],
            )

    def snapshot(self):
        with db_backend.connection(self.database) as conn:
            return conn.execute(
                "SELECT invite_id,status,resolved_at FROM mentor_applications ORDER BY invite_id"
            ).fetchall()


