from __future__ import annotations

from tests import mysql_client
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.past_life.past_life_limit import (
    PastLifeLimit,
)
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import (
    process_read_cache,
)


def _paths(player_db: Path, game_db: Path | None = None):
    return SimpleNamespace(player_db=player_db, game_db=game_db or player_db)


def test_past_life_rank_read_does_not_create_missing_database(tmp_path: Path) -> None:
    database = tmp_path / "missing-player.db"
    with patch(
        "nonebot_plugin_xiuxian_2.features.past_life.past_life_limit.get_paths",
        return_value=_paths(database),
    ):
        assert PastLifeLimit().get_all_field_data("best_score") == []
    assert not database.exists()


def test_past_life_rank_handler_uses_limit_read_model() -> None:
    source = (
        (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/past_life/presentation/past_life_commands.py'
    ).read_text(encoding="utf-8")
    handler = source.split("@past_rank_cmd.handle", 1)[1].split(
        "@reset_past_life_cmd.handle", 1
    )[0]
    assert "past_life_limit.public_rank_snapshot(30)" in handler
    assert "player_data_manager" not in handler
    reset_handler = source.split("@reset_past_life_cmd.handle", 1)[1].split(
        "# ═══ 工具函数 ═══", 1
    )[0]
    assert "if clear_history" in reset_handler
    assert "invalidate_snapshot_database(_paths.player_db)" in reset_handler


