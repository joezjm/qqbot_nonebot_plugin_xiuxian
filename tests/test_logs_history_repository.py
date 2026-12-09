from __future__ import annotations

from pathlib import Path
from tests import mysql_client
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.features.logs.history_repository import MessageHistoryRepository


class MessageHistoryRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="message-history-")
        self.root = Path(self.temp.name)
        self.database = self.root / "message.db"
        self._create_database()
        self.repository = MessageHistoryRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _create_database(self) -> None:
        with mysql_client.connect(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (1, "QQ", "b1", "recv", "group", "m1", "", "", "g1", "Group One", "u1", "Alice", "", "", "needle first", 0, "2026-10-08 10:00:00"),
                    (2, "QQ", "b1", "recv", "group", "m2", "", "", "g2", "Group Two", "u2", "Bob", "", "", "needle second", 0, "2026-10-08 11:00:00"),
                    (3, "QQ", "b1", "recv", "group", "m3", "", "", "g1", "Group One", "u1", "Alice", "", "", "older id newer row", 0, "2026-10-08 09:00:00"),
                    (4, "QQ", "b1", "recv", "private", "m4", "", "", "", "", "u3", "Carol", "C", "", "private needle", 0, "2026-10-08 12:00:00"),
                    (5, "OneBot V11", "b2", "recv", "group", "m5", "", "", "g1", "Other Adapter", "u1", "Alice", "", "", "needle other adapter", 0, "2026-10-08 14:00:00"),
                    (6, "QQ", "b1", "send", "group", "s6", "", "m1", "g1", "Group One", "", "Bot", "Bot", "", "sent needle", 0, "2026-10-08 13:00:00"),
                    (7, "QQ", "b1", "recv", "private", "m7", "", "", "", "", "u3", "Carol", "C", "", "private later", 0, "2026-10-07 12:00:00"),
                    (8, "QQ", "b1", "recv", "group", "m8", "", "", "g1", "Group One", "u1", "Alice", "", "", "previous date", 0, "2026-10-07 10:00:00"),
                ],
            )

    def _insert_batch_rows(self, start_id: int, count: int) -> None:
        with mysql_client.connect(self.database) as conn:
            conn.executemany(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        row_id, "QQ", "b1", "recv", "group", f"m{row_id}", "", "",
                        "g1", "Group One", "u1", "Alice", "", "", "batch item", 0,
                        "2026-10-08 15:00:00",
                    )
                    for row_id in range(start_id, start_id + count)
                ],
            )


if __name__ == "__main__":
    unittest.main()
