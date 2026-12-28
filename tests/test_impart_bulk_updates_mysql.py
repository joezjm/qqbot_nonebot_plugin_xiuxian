"""Daily impart jobs update every row in one statement that MySQL accepts.

The old statements filtered with ``rowid IN (SELECT MIN(rowid) FROM
xiuxian_impart GROUP BY user_id)``; MySQL rejects an UPDATE that reads its own
table in a subquery (1093), so 每日虚神界等级提升 and 每日传承抽卡次数重置 failed.
Decreasing must not compute a negative ``impart_lv - ?`` either: the bound
parameter is unsigned and MySQL raises 1690 before CASE clamps the value.
"""
from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

import nonebot

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init()

from nonebot_plugin_xiuxian_2.infrastructure.database import game_storage as legacy


class ImpartBulkUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.manager = object.__new__(legacy.XIUXIAN_IMPART_BUFF)
        # The file name selects the production impart_data schema (user_id primary key).
        self.manager.conn = legacy.db_backend.connect(Path(temporary.name) / "xiuxian_impart.db")
        self.manager._conn_lock = threading.RLock()
        self.addCleanup(self.manager.conn.close)
        self.manager.conn.execute("SELECT 1")
        self.manager.conn.commit()
        for user_id in ("u0", "u5", "u29", "u30"):
            self.manager._create_user(user_id)
        self.write("UPDATE xiuxian_impart SET impart_lv=?, impart_num=? WHERE user_id=?", (0, 3, "u0"))
        self.write("UPDATE xiuxian_impart SET impart_lv=?, impart_num=? WHERE user_id=?", (5, 4, "u5"))
        self.write("UPDATE xiuxian_impart SET impart_lv=?, impart_num=? WHERE user_id=?", (29, 1, "u29"))
        self.write("UPDATE xiuxian_impart SET impart_lv=?, impart_num=? WHERE user_id=?", (30, 0, "u30"))

    def write(self, sql, params=()):
        self.manager.conn.execute(sql, params)
        self.manager.conn.commit()

    def column(self, name):
        rows = self.manager.conn.execute(f"SELECT user_id, {name} FROM xiuxian_impart").fetchall()
        return {str(row[0]): int(row[1]) for row in rows}

    def test_increase_caps_at_thirty_for_every_user(self):
        self.manager.update_all_users_impart_lv(2, 1)
        self.assertEqual(self.column("impart_lv"), {"u0": 2, "u5": 7, "u29": 30, "u30": 30})

    def test_decrease_stops_at_zero_for_every_user(self):
        self.manager.update_all_users_impart_lv(6, 2)
        self.assertEqual(self.column("impart_lv"), {"u0": 0, "u5": 0, "u29": 23, "u30": 24})

    def test_unknown_operation_changes_nothing(self):
        self.manager.update_all_users_impart_lv(1, 3)
        self.assertEqual(self.column("impart_lv"), {"u0": 0, "u5": 5, "u29": 29, "u30": 30})

    def test_resets_clear_every_user(self):
        self.manager.impart_num_reset()
        self.assertEqual(set(self.column("impart_num").values()), {0})
        self.assertEqual(self.column("impart_lv"), {"u0": 0, "u5": 5, "u29": 29, "u30": 30})
        self.manager.impart_lv_reset()
        self.assertEqual(set(self.column("impart_lv").values()), {0})


if __name__ == "__main__":
    unittest.main()
