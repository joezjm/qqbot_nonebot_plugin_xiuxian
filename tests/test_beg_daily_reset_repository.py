from __future__ import annotations
from tests import mysql_client
from pathlib import Path
import pytest
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.beg.application import BegApplication
from nonebot_plugin_xiuxian_2.features.beg.daily_reset_repository import BegDailyResetSqlRepository
def _ready_database(path: Path) -> Path:
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('claimed',1),('clear',0),('legacy-null',NULL)")
        OperationLedger().ensure_schema(uow)
    return path