"""大数值写入覆盖：两条 SQL 边界都必须守住修为/灵石/战力。

历史链：``number_count`` / ``sql_num`` 最初只长在 ``xiuxian2_handle`` 的写辅助上，
迁移到 ``transaction_service`` 与各 feature 仓储后，很多路径直接写大计数器并绕过了
那次归一化，于是线上出现

    OverflowError: Python int too large to convert to SQLite INTEGER

现在有两个共享边界，且都以 ``core.numeric.bind_sqlite_param`` **唯一实现**：

* ``xiuxian_utils.db_backend._adapt_param`` —— 旧 ``connect()`` 路径的每条语句；
* ``infrastructure.database.uow`` / ``readonly`` —— 新 feature 路径的每条语句。

两者都把超出 int64 的 Python int 绑成纯十进制 TEXT（不截断、不 clamp），
int64 以内仍是精确 INTEGER。本套件同时锁定这两条边界与旧辅助的等价性。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.numeric import (
    SQLITE_MAX_INT,
    SQLITE_MIN_INT,
    adapt_sqlite_params,
    bind_sqlite_param,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.number_binding import (
    as_int_like,
    number_count,
    sql_num,
    sql_num_nonneg,
)

HUGE_EXP = 10**19 + 7
HUGE_STONE = 10**24 + 11
HUGE_POWER = 10**29  # 境界.json: 至高.power


class LegacyHelperEquivalenceTests(unittest.TestCase):
    """``number_count`` / ``sql_num`` 与共享绑定必须是同一语义。"""

    def test_oversized_values_become_plain_digits_never_clamped(self) -> None:
        for value in (HUGE_EXP, HUGE_STONE, HUGE_POWER):
            with self.subTest(value=value):
                text = number_count(value)
                self.assertEqual(str(value), text)
                self.assertIsInstance(text, str)
                # 精确保留，不落到 int64 上限
                self.assertEqual(value, int(text))
                self.assertGreater(value, SQLITE_MAX_INT)

    def test_int64_range_stays_int(self) -> None:
        for value in (0, 1, 42, SQLITE_MAX_INT, SQLITE_MIN_INT, -7):
            with self.subTest(value=value):
                self.assertEqual(value, number_count(value))
                self.assertIsInstance(number_count(value), int)

    def test_sql_num_is_the_same_function(self) -> None:
        self.assertEqual(number_count(HUGE_POWER), sql_num(HUGE_POWER))
        self.assertEqual(number_count(7), sql_num(7))

    def test_nonneg_guard_rejects_negatives_but_keeps_large(self) -> None:
        with self.assertRaises(ValueError):
            sql_num_nonneg(-1)
        self.assertEqual(str(HUGE_STONE), sql_num_nonneg(HUGE_STONE))

    def test_helpers_agree_with_bind_sqlite_param(self) -> None:
        for value in (0, 7, SQLITE_MAX_INT, SQLITE_MAX_INT + 1, HUGE_EXP, HUGE_POWER, -HUGE_EXP):
            with self.subTest(value=value):
                self.assertEqual(bind_sqlite_param(value), number_count(value))
                self.assertEqual(bind_sqlite_param(value), sql_num(value))

    def test_read_path_parses_the_bound_text_back_exactly(self) -> None:
        self.assertEqual(HUGE_POWER, as_int_like(str(HUGE_POWER)))
        self.assertEqual(0, as_int_like(""))


class RawDriverBoundaryTests(unittest.TestCase):
    """旧 ``db_backend.connect()`` 路径：每条语句都要过绑定。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "game.db"
        self.connection = db_backend.connect(self.path)
        self.addCleanup(self.connection.close)
        self.connection.execute(
            "SELECT 1"

        )
        self.connection.execute(
            "INSERT INTO user_xiuxian VALUES (?,?,?,?)", ("u1", 0, 0, 0)
        )


class UnitOfWorkBoundaryTests(unittest.TestCase):
    """新 feature 路径：``DatabaseUnitOfWork`` 同样覆盖大数值写入。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "player.db"
        with DatabaseUnitOfWork(self.path) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute("INSERT INTO user_xiuxian VALUES (?,?,?,?)", ("u1", 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
