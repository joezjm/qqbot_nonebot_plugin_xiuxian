from __future__ import annotations

from tests import mysql_client
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.features.admin.application import AdminApplication
from nonebot_plugin_xiuxian_2.features.admin.blackhouse_repository import (
    AdminBlackhouseSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_blackhouse
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def prepare_database(database: Path) -> None:
    with DatabaseUnitOfWork(database) as uow:
        uow.executemany(
            "INSERT INTO user_xiuxian VALUES(?,?,?)",
            (("free", "Free", 0), ("banned", "Banned", 1)),
        )
        apply_admin_blackhouse(uow)


@pytest.fixture
def repository(tmp_path):
    database = tmp_path / "game.db"
    prepare_database(database)
    return AdminBlackhouseSqlRepository(database)


def _player_banned(repository, user_id):
    with DatabaseUnitOfWork(repository.database, read_only=True) as uow:
        row = uow.query_one(
            "SELECT is_ban FROM user_xiuxian WHERE user_id=?", (user_id,)
        )
        return bool(row["is_ban"]) if row else None


def _receipt_count(repository):
    with DatabaseUnitOfWork(repository.database, read_only=True) as uow:
        return uow.query_one(
            "SELECT COUNT(*) AS count FROM admin_blackhouse_status_operations"
        )["count"]


