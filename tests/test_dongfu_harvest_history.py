"""玩家「我的洞府收获记录」只读聚合与命令合同。"""

from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.dongfu import migrations as dongfu_migrations
from nonebot_plugin_xiuxian_2.features.dongfu.harvest_history import (
    EMPTY_TEXT,
    DongfuHarvestHistoryApplication,
    format_dongfu_harvest_history,
)
from nonebot_plugin_xiuxian_2.features.dongfu.manifest import FEATURE
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
DONGFU = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/dongfu/presentation/dongfu_commands.py'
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
                dongfu_migrations.apply_dongfu_operations(uow)

    def add(
        self,
        operation_id: str,
        user_id: str,
        items: list[list[object]],
        *,
        failed_slots: list[str] | None = None,
        created_at: str = "2026-01-09 12:00:00",
    ) -> None:
        payload = [
            user_id,
            ["slot-1"],
            [1],
            items,
            failed_slots or [],
        ]
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO dongfu_harvest_operations("
                "operation_id,payload,rewards,created_at) VALUES (?,?,?,?)",
                (
                    operation_id,
                    json.dumps(payload, ensure_ascii=False),
                    json.dumps([[item[0], item[3]] for item in items]),
                    created_at,
                ),
            )

    def raw(self, operation_id: str, payload: str, created_at: str) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO dongfu_harvest_operations("
                "operation_id,payload,rewards,created_at) VALUES (?,?,?,?)",
                (operation_id, payload, "[]", created_at),
            )

    def tables(self) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }


class DongfuHarvestHistoryTests(unittest.TestCase):
    def _fixture(self, root: Path) -> HistoryFixture:
        fixture = HistoryFixture(root)
        fixture.add(
            "h1",
            "u",
            [[1, "灵草", "草药", 2], [2, "灵石袋", "道具", 1]],
            failed_slots=["slot-2"],
            created_at="2026-01-09 12:00:00",
        )
        fixture.add(
            "h2",
            "u",
            [[3, "灵果", "果实", 3]],
            created_at="2026-01-08 12:00:00",
        )
        fixture.add("h3", "u", [[1, "灵草", "草药", 9]], created_at="2026-01-01 12:00:00")
        fixture.add("h4", "x", [[4, "灵木", "材料", 1]], created_at="2026-01-09 12:00:00")
        return fixture


    def test_handler_manifest_and_help_contract(self) -> None:
        source = DONGFU.read_text(encoding="utf-8")
        self.assertIn(
            'on_command(\n    "我的洞府收获记录", aliases={"洞府收获记录", "灵田收获记录"}',
            source,
        )
        self.assertIn("dongfu_harvest_history_application.summary", source)
        self.assertIn("format_dongfu_harvest_history", source)
        self.assertIn('@guard_command("我的洞府收获记录")', source)
        self.assertIn("我的洞府收获记录", [spec.name for spec in FEATURE.commands])
        self.assertIn("- 我的洞府收获记录", source)
        self.assertIn("查看近7天收获物品", source)
        help_text = HELP.read_text(encoding="utf-8")
        self.assertIn("- 我的洞府收获记录", help_text)
        self.assertIn("近7天收获物品与数量", help_text)


if __name__ == "__main__":
    unittest.main()
