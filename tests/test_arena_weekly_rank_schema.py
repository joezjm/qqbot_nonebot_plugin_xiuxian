"""竞技场周降段维护表的启动迁移与请求路径无 DDL（定向合同）。

`ArenaWeeklyRankRepository._ensure_schema()` 原先在降段事务内
`CREATE TABLE IF NOT EXISTS arena(...)`、`ALTER TABLE arena ADD COLUMN ...` 以及
`CREATE TABLE IF NOT EXISTS arena_weekly_rank_reduction_operations/_targets(...)`。
这三张表其实已由启动迁移 `arena.006`（两张降段回执表）与 `arena.009`（`arena` + 列）
持有，请求路径重复 DDL 违反仓库级「请求路径不执行 DDL」合同。

本切片把关卡改成 schema 校验：缺表或缺列返回 `schema_missing` 且零写入。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.arena.migrations import (
    apply_arena_state,
    apply_arena_weekly_rank_reduction,
)
from nonebot_plugin_xiuxian_2.features.arena.weekly_rank_application import (
    ArenaWeeklyRankApplication,
)
from nonebot_plugin_xiuxian_2.features.arena.weekly_rank_repository import (
    ArenaWeeklyRankRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
FEATURE = ROOT / "nonebot_plugin_xiuxian_2" / "features" / "arena"
FACADE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/presentation/arena_commands.py'
WEEK = "2026-W29"


class Fixture:
    def __init__(self, root: Path) -> None:
        self.database = root / "player.db"

    def build(self, rows=(("u1", 1100, "青铜", 2), ("u2", 2000, "黄金", 3))) -> "Fixture":
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            apply_arena_state(uow)
            apply_arena_weekly_rank_reduction(uow)
        with db_backend.transaction(self.database) as conn:
            conn.executemany(
                "INSERT INTO arena(user_id,score,rank,win_streak) VALUES(%s,%s,%s,%s)", rows
            )
        return self

    def bare(self, *, table: str | None = None, columns: str = "user_id TEXT PRIMARY KEY") -> "Fixture":
        """Create only a partial `arena` so the gate must reject it."""
        with db_backend.transaction(self.database) as conn:
            if table:
                conn.execute(f'CREATE TABLE "{table}"({columns})')
        return self

    def tables(self) -> set[str]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }

    def rows(self) -> dict[str, tuple[int, str, int]]:
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0]): (int(row[1]), str(row[2]), int(row[3]))
                for row in conn.execute(
                    "SELECT user_id,score,rank,win_streak FROM arena ORDER BY user_id"
                ).fetchall()
            }

    def apply(self, week=WEEK, steps=2, chunk_size=500):
        return ArenaWeeklyRankApplication(self.database).reduce(
            week, steps, chunk_size=chunk_size, updated_at="2026-07-17 20:00:00"
        )


class SchemaGateTests(unittest.TestCase):
    pass