from __future__ import annotations
import json
from datetime import date, datetime, timezone
from pathlib import Path
import nonebot
import pytest
nonebot.init()
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.features.arena.state_repository import ARENA_FIELDS
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend
def _operations(database: Path):
    with db_backend.connection(database) as conn:
        return conn.execute(
            "SELECT operation_id,kind,period_key,snapshot "
            "FROM arena_state_operations ORDER BY operation_id"
        ).fetchall()
class FixedClock:
    def __init__(self, today: date) -> None:
        self._today = today
    def now(self):
        return datetime.combine(self._today, datetime.min.time(), tzinfo=timezone.utc)
def _migrate(database: Path) -> None:
    with DatabaseUnitOfWork(database) as uow:
        apply_arena_state(uow)
def _get(database: Path, today: date) -> dict:
    return ArenaStateApplication(database, clock=FixedClock(today)).get("user")
def _default_state(day="2026-07-14"):
    return {
        "score": 1000,
        "total_wins": 0,
        "total_losses": 0,
        "daily_challenges_used": 0,
        "daily_extra_challenges": 0,
        "daily_challenge_buys": 0,
        "last_reset_date": day,
        "last_buy_date": day,
        "last_challenge_time": "",
        "win_streak": 0,
        "max_win_streak": 0,
        "rank": "青铜",
        "honor_points": 0,
        "total_honor_earned": 0,
        "weekly_purchases": {"_last_reset": day},
    }
def test_production_facade_has_no_legacy_write_bypass():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena'
    facade = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/arena_limit.py').read_text(encoding="utf-8")
    repository = (Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/features/arena/state_repository.py").read_text(encoding="utf-8")
    handler = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/presentation/arena_commands.py').read_text(encoding="utf-8")
    assert "ArenaStateApplication" in facade
    assert "ArenaStateService" not in facade
    assert "update_or_write_data" not in facade
    assert "update_arena_data" not in facade
    assert "update_weekly_purchase" not in facade
    assert "buy_challenge_count" not in facade
    assert "reset_daily_challenges" not in facade
    assert "DatabaseUnitOfWork" in repository
    assert "arena_state_operations" in repository
    assert 'arena_info["last_buy_date"]' in handler