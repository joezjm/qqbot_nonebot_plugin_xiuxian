from __future__ import annotations

import json
from datetime import date
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


def _player_database(path):
    with DatabaseUnitOfWork(path) as uow:
        apply_boss_player_schema(uow)
    return path


def test_weekly_snapshot_uses_migrated_table_when_legacy_column_is_absent(tmp_path):
    player = _player_database(tmp_path / "player.db")
    stored = json.dumps({"_last_reset": "2026-09-14", "9": 1})
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(
            "INSERT INTO boss_weekly_purchases(user_id,weekly_purchases) VALUES('u',?)",
            (stored,),
        )

    snapshot = BossApplication(tmp_path / "game.db", player).weekly_purchases(
        "u", date(2026, 9, 17)
    )

    assert snapshot == {"_last_reset": "2026-09-14", "9": 1}


def test_weekly_snapshot_fails_closed_without_creating_database_or_schema(tmp_path):
    missing = tmp_path / "missing.db"

    snapshot = BossApplication(tmp_path / "game.db", missing).weekly_purchases(
        "u", date(2026, 9, 17)
    )

    assert snapshot is None
    assert not missing.exists()


