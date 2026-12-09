from __future__ import annotations
from tests import mysql_client
from pathlib import Path
import pytest
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.back.daily_pill_usage_reset_application import DailyPillUsageResetApplication
from nonebot_plugin_xiuxian_2.features.back.daily_pill_usage_reset_repository import DailyPillUsageResetSqlRepository
def _ready_database(path: Path) -> Path:
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        pass
        uow.execute(
            "INSERT INTO back VALUES"
            "('u1',1,'丹药',3),('u2',2,'丹药',0),('u3',3,'丹药',NULL),('u4',4,'药材',8)"
        )
        OperationLedger().ensure_schema(uow)
    return path