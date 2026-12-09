"""Bounded real invitation commands with isolated state and mock transport."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_assets import balances, backpack


def projection(probe):
    return {table: probe.rows(probe.context.paths.player_db, f"SELECT * FROM {table} ORDER BY rowid")
            for table in ("teams", "dungeon_team_members", "dungeon_team_invites", "dungeon_team_operations", "team_cd")}


def clock(timestamp=1795176000):
    return SimpleNamespace(now=lambda: datetime.fromtimestamp(timestamp, timezone.utc))

