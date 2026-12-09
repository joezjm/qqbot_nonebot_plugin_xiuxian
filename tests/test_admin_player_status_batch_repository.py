from __future__ import annotations

import json
from tests import mysql_client
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.admin.application import AdminApplication
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_player_status_batch_reset
from nonebot_plugin_xiuxian_2.features.admin.player_status_batch_repository import AdminPlayerStatusBatchResetSqlRepository


def _create_players(database: Path, count: int = 3) -> None:
    with DatabaseUnitOfWork(database) as uow:
        uow.executemany(
            "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?)",
            ((f"u{i:03}", 100 + i, 1, 2, 3, 4) for i in range(count)),
        )


def _migrate(database: Path) -> None:
    with DatabaseUnitOfWork(database) as uow:
        apply_admin_player_status_batch_reset(uow)


