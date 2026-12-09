from __future__ import annotations

from tests import mysql_client
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.training.event_context_repository import TrainingEventContextSqlRepository
from nonebot_plugin_xiuxian_2.features.training.event_repository import TrainingEventSqlRepository
from nonebot_plugin_xiuxian_2.features.training.event_planner import build_training_event_plan
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import TrainingLeaderboardSqlRepository
from nonebot_plugin_xiuxian_2.features.training.migrations import (
    apply_training_event_operations,
    apply_training_event_player,
    apply_training_event_resolutions,
    apply_training_leaderboard_indexes,
)


class _NothingRandom:
    def __init__(self) -> None:
        self._choices = iter(("nothing", "worldly"))

    def choices(self, values, weights=None):
        return [next(self._choices)]

    def choice(self, values):
        return values[0]


def _databases(tmp_path: Path, *, users: int = 1) -> tuple[Path, Path]:
    game = tmp_path / "game.db"
    player = tmp_path / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute(
            "SELECT 1"


        )
        uow.execute(
            "CREATE TABLE BuffInfo(user_id TEXT PRIMARY KEY,sub_buff INTEGER DEFAULT 0,"
            "faqi_buff INTEGER DEFAULT 0,armor_buff INTEGER DEFAULT 0)"
        )
        for index in range(users):
            user_id = "u" if index == 0 else f"u{index}"
            uow.execute(
                "INSERT INTO user_xiuxian VALUES (?,?,?,?,?,?,?)",
                (user_id, f"道友{index}", "筑基初期", 100, 200, 50, 3),
            )
        apply_training_event_operations(uow)
        apply_training_event_resolutions(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_training_event_player(uow)
        for index in range(users):
            user_id = "u" if index == 0 else f"u{index}"
            uow.execute(
                "INSERT INTO training(user_id,progress,last_time,points,completed,max_progress,last_event,weekly_purchases) "
                "VALUES (?,0,NULL,0,0,0,'','{}')",
                (user_id,),
            )
    return game, player


def _plan() -> dict:
    return {
        "expected_state": {
            "progress": 0,
            "last_time": None,
            "points": 0,
            "completed": 0,
            "max_progress": 0,
            "last_event": "",
            "weekly_purchases": {},
        },
        "state": {
            "progress": 1,
            "last_time": "2026-10-06 12:00:00",
            "points": 0,
            "completed": 0,
            "max_progress": 1,
            "last_event": "已结算事件",
            "weekly_purchases": {},
        },
        "expected_user": {"stone": 100, "exp": 200, "hp": 50, "mp": 3},
        "stone_delta": 10,
        "exp_delta": 0,
        "hp_delta": 0,
        "items": [{"id": 9, "name": "灵草", "type": "药材", "amount": 1}],
        "max_goods_num": 10,
        "message": "已结算事件",
    }


def test_event_planner_resolves_nothing_outcome_into_state_plan() -> None:
    state = {
        "progress": 4,
        "last_time": None,
        "points": 10,
        "completed": 2,
        "max_progress": 4,
        "last_event": "old",
        "weekly_purchases": {"_last_reset": "2026-10-06"},
    }

    plan = build_training_event_plan(
        user_id="u",
        training_state=state,
        context={
            "user": {"user_id": "u", "level": "筑基初期", "exp": 200, "stone": 100, "hp": 50, "mp": 3},
            "buff_info": {"sub_buff": 0, "faqi_buff": 0, "armor_buff": 0},
            "inventory": [],
        },
        now=datetime(2026, 10, 6, 12, 0),
        items=object(),
        random_source=_NothingRandom(),
        max_goods_num=99,
    )

    assert state["progress"] == 4
    assert plan["expected_state"]["progress"] == 4
    assert plan["state"]["progress"] == 5
    assert plan["state"]["last_time"] == "2026-10-06 12:00:00"
    assert plan["state"]["last_event"].endswith("心境略有提升")
    assert plan["stone_delta"] == plan["exp_delta"] == plan["hp_delta"] == 0
    assert plan["items"] == []


