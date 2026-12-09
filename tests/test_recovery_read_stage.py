from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import ConflictError, OperationConflictError
from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.features.bank.command_receipt_repository import BankCommandReceiptRepository
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.features.mixelixir.application import MixelixirApplication
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_refine_claim
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache


class RecoveryReadStageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "game.db"
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.ledger = OperationLedger()
        with DatabaseUnitOfWork(self.database) as uow:
            self.ledger.ensure_schema(uow)
            apply_mixelixir_refine_claim(uow)
            apply_bank_accounts(uow)
        self.app = MixelixirApplication(self.database, self.database, ledger=self.ledger)
        self.bank = BankCommandReceiptRepository(self.database)

    def _task(self, task="t", *, actor="u", recipe="r", status="ready", created="2026-01-01"):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO mixelixir_refine_tasks(task_id,user_id,recipe_set_id,recipe_key,"
                "status,materials_json,reward_quantity,created_at) VALUES(?,?,'custom',?,?, '[]',1,?)",
                (task, actor, recipe, status, created),
            )

    def _record(self, status, *, recipe="r"):
        with DatabaseUnitOfWork(self.database) as uow:
            self.ledger.begin(uow, "op", "mixelixir.refine_cost",
                              {"recipe_set_id": "custom", "recipe_key": recipe})
            if status in {"applied", "rejected"}:
                factory = getattr(OperationOutcome, status)
                self.ledger.finish(uow, factory("op", "mixelixir.refine_cost",
                                               message="terminal", data={"task_id": "t"}))
            else:
                uow.execute("UPDATE operation_ledger SET status=?", (status,))

    @contextmanager
    def _observe(self, module, *, deny=None):
        statements, connections = [], []

        @contextmanager
        def observed(*args, **kwargs):
            self.assertTrue(kwargs.get("read_only"))
            with DatabaseUnitOfWork(*args, **kwargs) as uow:
                connections.append(uow.connection)
                uow.connection.set_trace_callback(statements.append)
                if deny:
                    uow.connection.set_authorizer(
                        lambda action, table, *_: mysql_client.SQLITE_DENY
                        if action == mysql_client.SQLITE_READ and table == deny else mysql_client.SQLITE_OK
                    )
                yield uow

        with patch(f"nonebot_plugin_xiuxian_2.features.{module}.DatabaseUnitOfWork", observed):
            yield statements, connections

    def _state(self, operation="op", recipe="r", actor="u"):
        return self.app.refine_recovery_state(operation_id=operation, user_id=actor, recipe_key=recipe)

    def _receipt(self, operation="op", action="deposit", amount=10):
        return self.bank.find(operation_id=operation, user_id="u", action=action, amount=amount)


    def test_terminal_replay_short_circuits_tasks_and_preserves_outcome(self):
        for status in ("applied", "rejected"):
            with self.subTest(status=status):
                with DatabaseUnitOfWork(self.database) as uow:
                    uow.execute("DELETE FROM operation_ledger")
                self._record(status)
                with self._observe("mixelixir.application", deny="mixelixir_refine_tasks") as (sql, _):
                    replay, task = self._state()
                self.assertIsNone(task)
                self.assertEqual(replay.status, status)
                self.assertTrue(replay.replayed)
                self.assertEqual(replay, self.app.refine_cost_replay(operation_id="op", recipe_key="r"))
                self.assertFalse(any("FROM mixelixir_refine_tasks WHERE" in query for query in sql))


    def _legacy_tables(self):
        with DatabaseUnitOfWork(self.database) as uow:
            for table, columns in self.bank._LEGACY.values():
                fields = ",".join(columns)
                uow.execute(f"CREATE TABLE {table}(operation_id TEXT PRIMARY KEY,payload TEXT,{fields})")

    def _deposit(self):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("INSERT INTO bank_deposit_operations VALUES('op',?,10,0,990,110,'now')",
                        (json.dumps(["u", 10]),))


if __name__ == "__main__":
    unittest.main()
