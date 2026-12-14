"""Bounded departure commands against real matchers and isolated legacy engine."""

import json
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_assets import balances, backpack
from tests.parameter_cases_team_invite import clock, projection as team_projection


def projection(probe):
    return {**team_projection(probe), "dungeon_team_exit_operations": probe.rows(
        probe.context.paths.player_db, "SELECT * FROM dungeon_team_exit_operations ORDER BY rowid")}


def integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    for database in (probe.context.paths.player_db, probe.context.paths.game_db):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            assert uow.query_one("PRAGMA integrity_check") == {"integrity_check": "ok"}

