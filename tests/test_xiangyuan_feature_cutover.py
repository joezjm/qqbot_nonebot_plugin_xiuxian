from __future__ import annotations

import tempfile
from pathlib import Path

import nonebot
import pytest
from flask import Flask

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.application import BaseApplication
from nonebot_plugin_xiuxian_2.features.base.migrations import (
    apply_base_xiangyuan,
    apply_base_xiangyuan_player,
)
from nonebot_plugin_xiuxian_2.features.base.web import blueprint
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


def _databases(root: Path, *, migrate: bool = True) -> tuple[Path, Path]:
    game, player = root / "game.db", root / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES (?, ?)", ("giver", 2_000_000))
        uow.execute(
            "SELECT 1"


        )
        if migrate:
            apply_base_xiangyuan(uow)
    with DatabaseUnitOfWork(player) as uow:
        if migrate:
            apply_base_xiangyuan_player(uow)
    return game, player


def test_xiangyuan_migrations_are_split_by_database() -> None:
    migrations = build_migrations()
    game = {item.version for item in migrations_for_database(migrations, "game_db")}
    player = {item.version for item in migrations_for_database(migrations, "player_db")}
    assert "base.006" in game and "base.006" not in player
    assert "base.007" in player and "base.007" not in game


