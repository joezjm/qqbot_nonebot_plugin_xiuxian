"""玩家「我的通天塔记录」只读聚合与命令合同。"""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tower import migrations as tower_migrations
from nonebot_plugin_xiuxian_2.features.tower.history import (
    EMPTY_TEXT,
    TowerHistoryApplication,
    format_tower_history,
)
from nonebot_plugin_xiuxian_2.features.tower.manifest import FEATURE
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
TOWER = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/presentation/tower_commands.py'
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
                tower_migrations.apply_tower_settlement(uow)

    def add(
        self,
        operation_id: str,
        user_id: str,
        floor: int,
        *,
        success: bool = True,
        score: int = 100,
        stone: int = 50,
        exp: int = 80,
        stamina: int = 10,
        rewards: list[list[object]] | None = None,
        created_at: str = "2026-01-09 12:00:00",
    ) -> None:
        payload = json.dumps([user_id, floor, stamina], ensure_ascii=True)
        result = json.dumps(
            {
                "score": score,
                "stone": stone,
                "exp": exp,
                "floor": floor,
                "stamina_cost": stamina,
                "challenge_succeeded": success,
                "rewards": rewards or [],
            },
            ensure_ascii=True,
        )
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO tower_settlement_operations("
                "operation_id,payload,result_json,created_at) VALUES (?,?,?,?)",
                (operation_id, payload, result, created_at),
            )

    def raw(self, operation_id: str, payload: str, result: str, created_at: str) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO tower_settlement_operations("
                "operation_id,payload,result_json,created_at) VALUES (?,?,?,?)",
                (operation_id, payload, result, created_at),
            )

    def tables(self) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }


class TowerHistoryTests(unittest.TestCase):
    def _fixture(self, root: Path) -> HistoryFixture:
        fixture = HistoryFixture(root)
        fixture.add(
            "r1",
            "u",
            5,
            score=100,
            stone=50,
            exp=80,
            rewards=[[1, "灵草", "草药", 2]],
            created_at="2026-01-09 12:00:00",
        )
        fixture.add(
            "r2",
            "u",
            6,
            success=False,
            score=0,
            stone=0,
            exp=0,
            created_at="2026-01-08 12:00:00",
        )
        fixture.add("r3", "u", 0, score=0, stone=0, exp=0, created_at="2026-01-09 13:00:00")
        fixture.add("r4", "x", 9, created_at="2026-01-09 12:00:00")
        fixture.add("r5", "u", 3, created_at="2026-01-01 12:00:00")
        return fixture


    def test_handler_manifest_and_help_contract(self) -> None:
        source = TOWER.read_text(encoding="utf-8")
        self.assertIn(
            'on_command(\n    "我的通天塔记录", aliases={"通天塔记录", "爬塔记录"}',
            source,
        )
        self.assertIn("tower_history_application.summary", source)
        self.assertIn("format_tower_history", source)
        self.assertIn("我的通天塔记录", [spec.name for spec in FEATURE.commands])
        self.assertIn("- 我的通天塔记录", source)
        self.assertIn("查看近7天爬塔结果与奖励", source)
        help_text = HELP.read_text(encoding="utf-8")
        self.assertIn("- 我的通天塔记录", help_text)
        self.assertIn("近7天爬塔胜负、层数与奖励", help_text)


if __name__ == "__main__":
    unittest.main()
