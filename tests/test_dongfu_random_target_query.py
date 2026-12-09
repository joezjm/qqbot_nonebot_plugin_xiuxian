import asyncio
import ast
from collections import Counter
import itertools
from pathlib import Path
import shutil
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
from nonebot_plugin_xiuxian_2.features.dongfu.random_target_query import select_random_target
from nonebot_plugin_xiuxian_2.features.dongfu.random_target_repository import (
    CANDIDATE_PAGE_SIZE,
    DongfuCandidateReadError,
    DongfuRandomTargetSqlQueryRepository,
)
from nonebot_plugin_xiuxian_2.features.dongfu.repository import DongfuRepository
from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_dongfu_status_schema


DAY = "2026-10-03"
OPTIONS = dict(
    user_id="me", day=DAY, target_limit=3, base_plot_count=1,
    max_plot_count=3, fertilizer_max=10, seed_names={1: "seed"},
)


class Draws:
    def __init__(self, values=None):
        self.values = iter(values) if values is not None else None
        self.bounds = []

    def randint(self, low, high):
        self.bounds.append((low, high))
        value = next(self.values) if self.values is not None else 1
        assert low <= value <= high
        return value


def select(repository, draws=None, **overrides):
    return asyncio.run(select_random_target(
        repository, random_source=draws or Draws(), **(OPTIONS | overrides),
    ))


@pytest.fixture
def candidates(tmp_path):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(
            "SELECT 1"


        )
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("DROP TABLE dongfu_status")
    return DongfuRandomTargetSqlQueryRepository(game, player), player, game


def add(candidates, user_id, rowid=None, profile=True, **fields):
    _, player, game = candidates
    data = dict(
        user_id=user_id, built="1", plant_slots='[{"seed_id":1}]', plot_count="1",
        planting="0", plant_seed_id="0", plant_start="", plant_finish="",
        intrude_date=DAY, intrude_count="0",
    ) | fields
    if rowid is not None:
        data = {"rowid": rowid} | data
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(
            f"INSERT INTO dongfu_status ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",
            tuple(data.values()),
        )
    if profile:
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("INSERT INTO user_xiuxian VALUES (?,?)", (user_id, f"name-{user_id}"))


@pytest.mark.parametrize("cursors", ([1, 1], [3], [2, 1]))
def test_invalid_cursor_stream_fails_closed(cursors):
    repository = SimpleNamespace(
        upper_rowid=lambda: 2,
        page=lambda *_: [{"cursor": value, "user_id": "x", "is_built": False} for value in cursors],
    )
    assert select(repository) is None


def test_matcher_awaits_feature_and_has_no_full_list_or_profile_loop():
    source = (((Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2")) / 'features/dongfu/presentation/dongfu_commands.py').read_text(encoding="utf-8")
    tree = ast.parse(source)
    helper = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "_get_random_dongfu_target")
    helper_source = ast.get_source_segment(source, helper)
    assert "await dongfu_application.random_target(" in helper_source
    assert "day=_today_str()" in helper_source and "random_source=runtime_random" in helper_source
    assert "await _get_random_dongfu_target(my_uid)" in source
    assert all(token not in helper_source for token in ("list_users_by_fields", "get_fields", "get_user_info_with_id", "choice(", "candidates"))
