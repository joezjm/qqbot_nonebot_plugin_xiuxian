"""玩家「我的宗门任务记录」只读聚合与命令合同。"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sect import migrations as sect_migrations
from nonebot_plugin_xiuxian_2.features.sect.manifest import FEATURE
from nonebot_plugin_xiuxian_2.features.sect.task_history import (
    EMPTY_TEXT,
    SectTaskHistoryApplication,
    format_sect_task_history,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
SECT = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py'
HELP = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'

NOW = datetime(2026, 1, 10, 12, 0, 0)


class FixedClock:
    def now(self) -> datetime:
        return NOW


class HistoryFixture:
    def __init__(self, root: Path, *, migrate: bool = True) -> None:
        self.database = root / "game.db"
        if migrate:
            with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
                sect_migrations.apply_sect_task_settlement_operations(uow)
                sect_migrations.apply_sect_task_weekly_event_status(uow)

    def add(
        self,
        operation_id: str,
        user_id: str,
        *,
        period: str = "2026-01-05",
        cost_type: str = "hp",
        cost: int = 100,
        exp_reward: int = 500,
        sect_reward: int = 20,
        materials_reward: int = 200,
        created_at: str = "2026-01-09 12:00:00",
    ) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO sect_task_settlement_operations("
                "operation_id,user_id,sect_id,period,cost_type,cost,"
                "exp_reward,sect_reward,materials_reward,created_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    operation_id,
                    user_id,
                    1,
                    period,
                    cost_type,
                    cost,
                    exp_reward,
                    sect_reward,
                    materials_reward,
                    created_at,
                ),
            )

    def tables(self) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }


class SectTaskHistoryTests(unittest.TestCase):
    def _fixture(self, root: Path) -> HistoryFixture:
        fixture = HistoryFixture(root)
        fixture.add("r1", "u", created_at="2026-01-09 12:00:00")
        fixture.add(
            "r2",
            "u",
            cost_type="stone",
            cost=50,
            exp_reward=300,
            sect_reward=10,
            materials_reward=100,
            created_at="2026-01-08 12:00:00",
        )
        fixture.add("r3", "u", created_at="2026-01-01 12:00:00")
        fixture.add("r4", "x", created_at="2026-01-09 12:00:00")
        return fixture


    def test_handler_manifest_and_help_contract(self) -> None:
        source = SECT.read_text(encoding="utf-8")
        self.assertIn(
            'on_command(\n    "我的宗门任务记录", aliases={"宗门任务记录"}', source
        )
        self.assertIn("sect_task_history_application.summary", source)
        self.assertIn("format_sect_task_history", source)
        self.assertIn("我的宗门任务记录", [spec.name for spec in FEATURE.commands])
        self.assertIn("- 我的宗门任务记录", source)
        self.assertIn("查看近7天任务结算与奖励", source)
        help_text = HELP.read_text(encoding="utf-8")
        self.assertIn("- 我的宗门任务记录", help_text)
        self.assertIn("近7天宗门任务消耗与奖励", help_text)


if __name__ == "__main__":
    unittest.main()
