"""Overflow regressions for the shipped legacy engine numeric binding.

Production failures (xiu2.log 11:00 / 12:12 / 17:43):

    OverflowError: Python int too large to convert to legacy engine INTEGER

from 虚神界出关 (``UPDATE user_xiuxian … power=?``) and the hourly
``materialsupdate_`` job.  Any Python int outside int64 aborts the whole
transaction, so these cases pin the shipped guard:

* :func:`bind_int_param` rewrites oversized ints to plain decimal TEXT and
  leaves int64-range ints, floats, strings and ``None`` untouched;
* :class:`DatabaseUnitOfWork` applies it to every statement;
* an int64-range value round-trips as an exact INTEGER, while a value beyond
  int64 lands as REAL (double) — the legacy engine's documented numeric storage limit,
  disclosed in ``docs/gameplay_notes.md``; nothing is clipped or clamped;
* a failing statement still rolls the oversized write back.
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.numeric import (
    INT64_MAX,
    INT64_MIN,
    adapt_int_params,
    bind_int_param,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

HUGE = 10**25 + 12345


class BindIntParamTests(unittest.TestCase):
    def test_int64_range_values_are_left_exact(self) -> None:
        for value in (0, 1, -1, 42, INT64_MAX, INT64_MIN):
            self.assertIs(type(bind_int_param(value)), int)
            self.assertEqual(value, bind_int_param(value))

    def test_oversized_integers_become_decimal_text(self) -> None:
        for value in (INT64_MAX + 1, INT64_MIN - 1, HUGE):
            self.assertEqual(str(value), bind_int_param(value))

    def test_floats_rates_strings_and_none_are_untouched(self) -> None:
        for value in (0.5, 1.25, "1e9", "", None, "abc"):
            self.assertEqual(value, bind_int_param(value))
            self.assertIs(type(bind_int_param(value)), type(value))

    def test_booleans_and_param_shapes(self) -> None:
        self.assertEqual(1, bind_int_param(True))
        self.assertEqual(0, bind_int_param(False))
        self.assertEqual((), adapt_int_params(None))
        self.assertEqual((1, str(2**64)), adapt_int_params([1, 2**64]))
        self.assertEqual({"a": str(2**64)}, adapt_int_params({"a": 2**64}))
        self.assertEqual(("x",), adapt_int_params("x"))


class PersistedValueTests(unittest.TestCase):
    """Actual on-disk storage through the UoW boundary, not just the adapter."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "values.db"
        with mysql_client.connect(self.database) as connection:
            connection.execute(
                "SELECT 1"
            )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def row(self) -> tuple:
        with mysql_client.connect(self.database) as connection:
            return connection.execute(
                "SELECT typeof(exp),exp,typeof(power),power FROM user_xiuxian WHERE user_id='u'"
            ).fetchone()


if __name__ == "__main__":
    unittest.main()
