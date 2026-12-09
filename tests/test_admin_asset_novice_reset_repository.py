from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.admin_asset.novice_reset_repository import AdminNoviceResetSqlRepository


@pytest.fixture
def novice_reset_db(tmp_path: Path) -> Path:
    database = tmp_path / "game.sqlite3"
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('claimed',1)")
        uow.execute("INSERT INTO user_xiuxian VALUES('fresh',0)")
        uow.execute("INSERT INTO user_xiuxian VALUES('claimed',1)")
        OperationLedger().ensure_schema(uow)
    return database


