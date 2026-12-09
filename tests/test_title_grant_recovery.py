from __future__ import annotations

import json
from tests import mysql_client
from types import SimpleNamespace

import pytest

from nonebot_plugin_xiuxian_2.features.title.application import TitleApplication
from nonebot_plugin_xiuxian_2.features.title.migrations import apply_title_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


@pytest.fixture
def grant(tmp_path):
    database = tmp_path / "player.db"
    with DatabaseUnitOfWork(database) as uow:
        apply_title_schema(uow)
        OperationLedger().ensure_schema(uow)
        uow.execute("INSERT INTO title VALUES('other','[\"9\"]','9')")
        uow.execute("CREATE TABLE isolated_grant_effect(value INTEGER)")
    return SimpleNamespace(database=database, app=TitleApplication(database))


def sql(fixture, statement):
    with mysql_client.connect(fixture.database) as conn:
        conn.execute(statement)


def snapshot(fixture):
    with mysql_client.connect(fixture.database) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return tuple(conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall() for table in (
            "title", "title_transaction_operations", "operation_ledger", "operation_audit", "isolated_grant_effect"))


def execute(fixture, operation="grant"):
    return fixture.app.grant(operation_id=operation, user_id="u", expected_unlocked=[], title_id="30101")


WRITE_FAULTS = [
    ("BEFORE INSERT ON title", "SELECT RAISE(IGNORE)", "state_write_rejected"),
    ("AFTER INSERT ON title", "UPDATE title SET unlocked='[]' WHERE user_id=NEW.user_id", "state_projection_mismatch"),
    ("BEFORE INSERT ON title_transaction_operations", "SELECT RAISE(IGNORE)", "receipt_write_rejected"),
    ("AFTER INSERT ON title_transaction_operations", "UPDATE title_transaction_operations SET payload='[]' WHERE operation_id=NEW.operation_id", "receipt_projection_mismatch"),
    ("AFTER INSERT ON title_transaction_operations", "UPDATE title SET equipped='wrong' WHERE user_id='u'", "state_projection_mismatch"),
    ("AFTER INSERT ON operation_audit", "UPDATE title SET unlocked='[]' WHERE user_id='u'", "state_projection_mismatch"),
    ("AFTER INSERT ON operation_audit", "UPDATE title_transaction_operations SET title_id='wrong' WHERE operation_id=NEW.operation_id", "receipt_projection_mismatch"),
    ("AFTER INSERT ON operation_audit", "UPDATE operation_ledger SET request_hash='wrong' WHERE operation_id=NEW.operation_id", "ledger_projection_mismatch"),
    ("AFTER INSERT ON operation_audit", "UPDATE operation_ledger SET result_json='not-json' WHERE operation_id=NEW.operation_id", "ledger_projection_mismatch"),
]


