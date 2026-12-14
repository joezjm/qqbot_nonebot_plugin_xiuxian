"""Unlock genuine eligible titles through live commands and isolated legacy engine."""

import json
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_team_leave import integrity
from tests.parameter_cases_team_view import database_projection


def eligible_player(probe, module, *, existing=True, count=30):
    probe.managers[1].update_or_write_data("900001", "statistics", "修仙签到", count)
    player = probe.context.paths.player_db
    probe.seed(player, "DELETE FROM title WHERE user_id='900001'")
    if existing:
        probe.seed(player, "INSERT INTO title(user_id,unlocked,equipped) VALUES('900001','[]','')")
    snapshot = module.get_title_condition_snapshot("900001")
    assert snapshot.statistics["修仙签到"] == count
    unlockable = module.find_unlockable_titles("900001", snapshot=snapshot, unlocked_title_ids=[])
    if count == 30:
        assert {"30001", "30002"} <= {title["id"] for title in unlockable}, unlockable
    return unlockable


def business_projection(probe):
    return {name: [table for table in tables if table[0]["name"] not in {"operation_ledger", "operation_audit", "sqlite_sequence"}]
            for name, tables in database_projection(probe).items()}

