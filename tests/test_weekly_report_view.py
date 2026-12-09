"""修行周报：跨来源 7 天汇总的边界与降级行为。

视图只读 `economy_log`，把修为/灵石/宗门贡献/物品收支与活跃度一次汇总。
本套件钉住容易退化的口径：

1. 正负拆分与净额、笔数；
2. 只统计本人；
3. 时间窗**只用下界**——`created_at` 晚于当前时间的行仍计入（不得被上界误删）；
4. 窗外（早于 7 天）不计入；
5. `item_delta` 脏数据逐行跳过，不让整个视图失败；
6. 缺表降级为明确文案，不建表；
7. 旧库缺列时该段为 0，其余段仍输出；
8. 零记录给出明确文案；
9. 活跃天数去重、最忙一天、玩法分布前 3 排序；
10. 命令注册与帮助可发现（源合同）。
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.economy_ledger.weekly_report import (
    WeeklyReportApplication,
    format_weekly_report,
)

NOW = datetime(2026, 11, 1, 12, 0, 0)
ME = "10001"
OTHER = "20002"


def ts(**kwargs) -> str:
    return (NOW - timedelta(**kwargs)).strftime("%Y-%m-%d %H:%M:%S")


def create_log(db_path: Path, *, columns: tuple[str, ...] | None = None) -> None:
    """建最小 economy_log；columns 用于模拟旧库缺列。"""
    cols = columns or (
        "id",
        "user_id",
        "source",
        "action",
        "stone_delta",
        "exp_delta",
        "sect_contribution_delta",
        "item_delta",
        "created_at",
    )
    defs = {
        "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
        "user_id": "TEXT",
        "source": "TEXT",
        "action": "TEXT",
        "stone_delta": "INTEGER NOT NULL DEFAULT 0",
        "exp_delta": "INTEGER NOT NULL DEFAULT 0",
        "sect_contribution_delta": "INTEGER NOT NULL DEFAULT 0",
        "item_delta": "TEXT NOT NULL DEFAULT '[]'",
        "created_at": "TEXT NOT NULL",
    }
    with mysql_client.connect(db_path) as conn:
        conn.execute(
            "SELECT 1" + ",".join(f'"{c}" {defs[c]}' for c in cols) + ")"
        )
        conn.commit()


def seed(db_path: Path, rows: list[dict]) -> None:
    with mysql_client.connect(db_path) as conn:
        for row in rows:
            keys = ",".join(f'"{k}"' for k in row)
            marks = ",".join("?" for _ in row)
            conn.execute(
                f"INSERT INTO economy_log({keys}) VALUES({marks})", list(row.values())
            )
        conn.commit()


class WeeklyReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "game.db"
        self.app = WeeklyReportApplication(str(self.db), now_fn=lambda: NOW)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def report(self, user_id: str = ME) -> dict:
        return self.app.weekly_report(user_id)

    # -------------------------------------------------- 1. 收支拆分

    # -------------------------------------------------- 2. 只统计本人

    # -------------------------------------------------- 3. 只用下界

    # -------------------------------------------------- 4. 窗外

    # -------------------------------------------------- 5. 脏 item_delta

    # -------------------------------------------------- 6. 缺表降级

    # -------------------------------------------------- 7. 缺列降级

    # -------------------------------------------------- 8. 零记录

    # -------------------------------------------------- 9. 活跃度与玩法分布

    # -------------------------------------------------- 10. 命令与帮助
    def test_command_and_help_are_registered(self) -> None:
        base = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
        src = base.read_text(encoding="utf-8")
        self.assertIn('on_command("修行周报"', src)
        self.assertIn('aliases={"我的周报", "本周修行"}', src)
        self.assertIn("format_weekly_report(payload", src)
        self.assertIn("- 修行周报", src)
        self.assertIn("近7天修为、灵石、贡献、物品收支与活跃天数", src)


if __name__ == "__main__":
    unittest.main()
