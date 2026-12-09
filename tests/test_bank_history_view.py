from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.bank.account_info_application import (
    BankAccountInfoApplication,
)
from nonebot_plugin_xiuxian_2.features.bank.command_application import (
    BankCommandApplication,
)
from nonebot_plugin_xiuxian_2.features.bank.command_replies import render_bank_reply
from nonebot_plugin_xiuxian_2.features.bank.history_view import (
    BankOperationView,
    render_bank_history,
)
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
class BankHistoryViewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            uow.execute("INSERT INTO user_xiuxian VALUES('u1',70)")
            apply_bank_accounts(uow)
            uow.execute(
                "INSERT INTO bank_accounts(user_id,saved_stone,bank_level,updated_at) "
                "VALUES('u1',30,'1','2026-10-29T10:00:00')"
            )
        self.application = BankAccountInfoApplication(self.database)
    def tearDown(self) -> None:
        self.temp.cleanup()
    def insert(
        self,
        operation_id: str,
        *,
        user_id: str = "u1",
        deposited: int = 10,
        interest: int = 0,
        wallet_after: int = 70,
        saved_after: int = 30,
        created_at: str = "2026-10-29T10:00:00",
        payload: str | None = None,
    ) -> None:
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            uow.execute(
                "INSERT INTO bank_account_operations("
                "operation_id,user_id,payload,deposited,interest,wallet_after,saved_after,created_at"
                ") VALUES(?,?,?,?,?,?,?,?)",
                (
                    operation_id,
                    user_id,
                    payload if payload is not None else json.dumps(["u1", deposited, interest, 1000, "1"]),
                    deposited,
                    interest,
                    wallet_after,
                    saved_after,
                    created_at,
                ),
            )
if __name__ == "__main__":
    unittest.main()