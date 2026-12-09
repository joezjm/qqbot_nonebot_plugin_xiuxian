from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.features.base.application import BaseApplication
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stone_contest_operations
from nonebot_plugin_xiuxian_2.features.base.web import blueprint
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def _database(root: Path) -> tuple[Path, Path]:
    game, player = root / "game.db", root / "player.db"
    with DatabaseUnitOfWork(game, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES('payer',100)")
        uow.execute("INSERT INTO user_xiuxian VALUES('receiver',10)")
        apply_base_stone_contest_operations(uow)
    with DatabaseUnitOfWork(player, immediate=True):
        pass
    return game, player


