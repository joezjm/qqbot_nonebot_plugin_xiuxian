from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.work.admin_refresh_reset_repository import WorkAdminRefreshResetSqlRepository


@pytest.fixture
def work_reset_db(tmp_path: Path) -> Path:
    database = tmp_path / "game.sqlite3"
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO user_xiuxian VALUES(?,?)",
            (("duplicate", 1), ("duplicate", 0), ("same", 5), ("null", None)),
        )
        OperationLedger().ensure_schema(uow)
    return database


