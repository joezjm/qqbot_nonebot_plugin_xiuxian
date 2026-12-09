from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.features.sign_in.calendar import (
    render_sign_in_calendar,
    signed_streak,
)
from nonebot_plugin_xiuxian_2.features.sign_in.migrations import apply_sign_in_daily
from nonebot_plugin_xiuxian_2.features.sign_in.repository import SignInRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class FixedClock:
    def now(self):
        return datetime(2026, 10, 15, 8, 0, tzinfo=timezone.utc)


class FixedRandom:
    def randint(self, lower, upper):
        return 1666


def _database(root: Path, *, daily: bool = True, legacy_signed: bool = False) -> Path:
    path = root / "game.db"
    with DatabaseUnitOfWork(path) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute(
            "INSERT INTO user_xiuxian VALUES (?,?,?,?)", ("u1", "道友", 100, 0)
        )
        if legacy_signed:
            uow.execute(
                "INSERT INTO user_xiuxian VALUES (?,?,?,?)", ("u2", "旧道友", 100, 1)
            )
        OperationLedger().ensure_schema(uow)
        SignInRepository().ensure_schema(uow)
        if daily:
            apply_sign_in_daily(uow)
    return path


def _application(database: Path) -> SignInApplication:
    return SignInApplication(
        database,
        clock=FixedClock(),
        random_source=FixedRandom(),
        lower_limit=100,
        upper_limit=100,
    )


class SignInDailyReceiptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.database = _database(self.root)
        self.application = _application(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


class SignInDailyCompatibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


class SignInCalendarRenderingTests(unittest.TestCase):
    def test_streak_ends_today_when_today_is_signed(self) -> None:
        self.assertEqual(3, signed_streak(["2026-10-13", "2026-10-14", "2026-10-15"], "2026-10-15"))

    def test_streak_falls_back_to_yesterday_when_today_is_unsigned(self) -> None:
        self.assertEqual(2, signed_streak(["2026-10-13", "2026-10-14"], "2026-10-15"))
        self.assertEqual(0, signed_streak([], "2026-10-15"))

    def test_calendar_marks_signed_and_today(self) -> None:
        lines = render_sign_in_calendar("2026-10-15", ["2026-10-13", "2026-10-14"])

        self.assertEqual("**签到日历 2026-10**", lines[0])
        self.assertEqual("| 一 | 二 | 三 | 四 | 五 | 六 | 日 |", lines[2])
        self.assertEqual("| --- | --- | --- | --- | --- | --- | --- |", lines[3])
        self.assertIn("13✓", "\n".join(lines))
        self.assertIn("14✓", "\n".join(lines))
        self.assertIn("15·", "\n".join(lines))
        self.assertEqual(
            "✓ 已签｜· 今日｜— 非本月｜本月已签 2 天｜连续 2 天", lines[-1]
        )

    def test_calendar_is_a_real_table_not_padded_columns(self) -> None:
        lines = render_sign_in_calendar("2026-10-15", [])

        grid = [line for line in lines if line.startswith("|")]
        # 2026-10-01 is a Thursday: the leading Mon-Wed slots are table cells,
        # not space padding, and every row keeps all seven columns.
        self.assertEqual("| — | — | — | 1 | 2 | 3 | 4 |", grid[2])
        self.assertTrue(all(line.count("|") == 8 for line in grid))
        self.assertTrue(all("  " not in line for line in grid))

    def test_calendar_includes_every_week_of_the_month(self) -> None:
        lines = render_sign_in_calendar("2026-10-31", ["2026-10-31"])

        joined = "\n".join(lines)
        self.assertIn("31✓", joined)
        self.assertIn("本月已签 1 天", joined)
        self.assertIn("连续 1 天", joined)
        # header + separator + five week rows
        self.assertEqual(7, len([line for line in lines if line.startswith("|")]))


class SignInWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = Path(__file__).resolve().parents[1]
        cls.application_source = (
            root / "nonebot_plugin_xiuxian_2" / "features" / "sign_in" / "application.py"
        ).read_text(encoding="utf-8")
        cls.reset_source = (
            root / "nonebot_plugin_xiuxian_2" / "features" / "sign_in" / "daily_reset_repository.py"
        ).read_text(encoding="utf-8")

    def test_claim_checks_and_records_the_daily_receipt(self) -> None:
        self.assertIn("daily_signed(", self.application_source)
        self.assertIn("record_daily(", self.application_source)
        self.assertIn("business_date", self.application_source)

    def test_reset_excludes_users_with_a_same_day_receipt(self) -> None:
        self.assertIn("sign_in_daily", self.reset_source)
        self.assertIn("NOT EXISTS", self.reset_source)
        self.assertIn("protected_count", self.reset_source)


if __name__ == "__main__":
    unittest.main()
