"""我的药浴记录：只读个人药浴回执视图（P4）。"""

from __future__ import annotations

import json
from tests import mysql_client
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from nonebot_plugin_xiuxian_2.features.tianti_training.bath_history import (
    EMPTY_TEXT,
    MISSING_TEXT,
    TiantiBathHistoryApplication,
    format_tianti_bath_history,
)

TABLE_DDL = (
    "SELECT 1"


)


class _Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class BathHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "game.db"
        self.now = datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)
        with mysql_client.connect(self.db) as conn:
            conn.execute(TABLE_DDL)
            conn.commit()
        self.app = TiantiBathHistoryApplication(self.db, clock=_Clock(self.now))

    # ---------------------------------------------------------------- helpers
    def _insert(self, operation_id, user_id, consumed, effect, created_at=None, end_time=None, days_ago_hours=0):
        payload = {"plan": consumed, "effect": effect}
        plan_text = "、".join(f"{c['name']}x{c['amount']}" for c in consumed)
        result = {
            "consumed": consumed,
            "effect": effect,
            "bath_name": "测试药浴（" + plan_text + "）",
            "end_time": end_time or (self.now + timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
        }
        created = created_at or (self.now - timedelta(hours=days_ago_hours)).strftime("%Y-%m-%d %H:%M:%S")
        with mysql_client.connect(self.db) as conn:
            conn.execute(
                "INSERT INTO tianti_medicine_bath_operations(operation_id,user_id,request_json,result_json,created_at) "
                "VALUES(?,?,?,?,?)",
                (operation_id, user_id, json.dumps(payload, ensure_ascii=False),
                 json.dumps(result, ensure_ascii=False), created),
            )
            conn.commit()

    # ---------------------------------------------------------------- summary


    # ---------------------------------------------------------------- degrade

    def test_missing_database_file_does_not_create_one(self):
        with TemporaryDirectory() as other:
            absent = Path(other) / "nope.db"
            app = TiantiBathHistoryApplication(absent, clock=_Clock(self.now))
            self.assertFalse(app.summary("u1")["ok"])
            self.assertFalse(absent.exists())

    def test_missing_column_degrades(self):
        with TemporaryDirectory() as other:
            partial = Path(other) / "partial.db"
            with mysql_client.connect(partial) as conn:
                conn.execute("SELECT 1")
                conn.commit()
            app = TiantiBathHistoryApplication(partial, clock=_Clock(self.now))
            self.assertFalse(app.summary("u1")["ok"])

            without_request = Path(other) / "without-request.db"
            with mysql_client.connect(without_request) as conn:
                conn.execute(
                    "SELECT 1"


                )
                conn.commit()
            app = TiantiBathHistoryApplication(
                without_request, clock=_Clock(self.now)
            )
            self.assertEqual(app.summary("u1")["notice"], EMPTY_TEXT)


    def test_empty_user_id_is_refused(self):
        summary = self.app.summary("")
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["notice"], MISSING_TEXT)

    # ---------------------------------------------------------------- render


    # ---------------------------------------------------------------- wiring
    def test_handler_and_help_contract(self):
        source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/tianti/presentation/tianti_commands.py'
        ).read_text(encoding="utf-8")
        self.assertIn('on_command(\n    "我的药浴记录", aliases={"药浴记录"}', source)
        self.assertIn("format_tianti_bath_history(summary)", source)
        self.assertIn(
            'tianti_bath_history_application.summary(str(user_info["user_id"]))',
            source,
        )
        self.assertNotIn("args.extract_plain_text", source.split("tianti_bath_history.handle")[1])
        # 帮助块登记（发现性合同由 test_help_discoverability 覆盖）
        self.assertIn("- 我的药浴记录", source)


class BathLifecycleHelperTests(unittest.TestCase):
    """P1–P3 纯渲染 helper 的形态断言。"""

    def test_render_bath_status_three_states(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import (
            BathStatus,
            render_bath_remaining_suffix,
            render_bath_status,
        )

        active = BathStatus("active", name="卯午生机药浴", effect=1.5,
                            end_time=datetime(2026, 11, 8, 15, 0), remaining_minutes=180)
        text = render_bath_status(active, percent=lambda value: f"{value * 100:.2f}".rstrip("0").rstrip("."))
        self.assertIn("卯午生机药浴", text)
        self.assertIn("150%", text)
        self.assertIn("剩余 180 分钟", text)
        self.assertIn("剩余 180 分钟", render_bath_remaining_suffix(active))

        expired = BathStatus("expired", name="子卯阴息药浴", effect=1.8,
                             end_time=datetime(2026, 11, 8, 5, 0))
        expired_text = render_bath_status(expired)
        self.assertIn("上次药浴已结束", expired_text)
        self.assertIn("子卯阴息药浴", expired_text)
        self.assertEqual(render_bath_remaining_suffix(expired), "")

        self.assertEqual(render_bath_status(BathStatus("none")), "\n药浴：无")

    def test_render_bath_schedule_marks_current_only(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import (
            bath_schedule,
            render_bath_schedule,
        )

        config = (
            {"name": "子卯阴息", "start": 23, "end": 5, "herbs": {"夜交藤"}},
            {"name": "卯午生机", "start": 5, "end": 11, "herbs": {"恒心草"}},
        )
        lines = render_bath_schedule(bath_schedule(config, datetime(2026, 11, 8, 9, 30)))
        self.assertTrue(lines[0].startswith("· 子卯阴息"))
        self.assertTrue(lines[1].startswith("◇ 卯午生机"))
        self.assertIn("本时段剩余 1 小时 30 分钟", lines[1])


if __name__ == "__main__":
    unittest.main()
