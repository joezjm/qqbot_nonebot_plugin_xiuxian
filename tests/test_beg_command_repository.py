from __future__ import annotations
import json
from tests import mysql_client
from unittest.mock import patch
import pytest
from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.beg import command_repository as command_repository_module
from nonebot_plugin_xiuxian_2.features.beg.command_repository import BegCommandRepository, BegCommandSchemaError
from nonebot_plugin_xiuxian_2.features.beg.repository import BegRepository
@pytest.fixture
def reader(tmp_path):
    database = tmp_path / "game.db"
    with DatabaseUnitOfWork(database) as uow:
        OperationLedger().ensure_schema(uow)
        BegRepository.ensure_schema(uow)
        uow.execute("INSERT INTO user_xiuxian VALUES('u','2026-10-07 10:00:00',100,NULL,'root','level',NULL,0)")
    return BegCommandRepository(database)
def store(reader, *, action="daily_settle", user="u", status="applied", data=None):
    ledger = OperationLedger()
    with DatabaseUnitOfWork(reader.database) as uow:
        ledger.begin(uow, "event", f"beg.{action}", {"user_id": user})
        if status == "started":
            return
        if data is None:
            data = {"status": status, "stone_reward": 10, "stone": 110}
        outcome = OperationOutcome(
            status=status, operation_id="event", action=f"beg.{action}", data=data,
            code=data.get("status") if status != "applied" else None,
        )
        ledger.finish(uow, outcome)