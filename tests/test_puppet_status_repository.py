from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.puppet.migrations import apply_puppet_status
from nonebot_plugin_xiuxian_2.features.puppet.status_repository import PuppetStatusSqlRepository


@pytest.fixture
def puppet_status_db(tmp_path: Path) -> Path:
    database = tmp_path / "game.sqlite3"
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO user_xiuxian VALUES(?,?)",
            (("duplicate", 0), ("duplicate", 1), ("first", 1), ("off", 0)),
        )
        OperationLedger().ensure_schema(uow)
    return database


