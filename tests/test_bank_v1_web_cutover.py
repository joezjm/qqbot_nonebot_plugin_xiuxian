from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from flask import Flask
from nonebot_plugin_xiuxian_2.adapters.web.blueprints.bank import create_blueprint
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.application import BankApplication
from nonebot_plugin_xiuxian_2.features.bank.domain import BankDepositRequest
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts, apply_bank_legacy_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
class BankV1WebCutoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as connection:
            connection.execute("INSERT INTO user_xiuxian VALUES ('u1', 1000)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_bank_accounts(uow)
            apply_platform_schema(uow)
        with mysql_client.connect(self.player) as connection:
            pass
            connection.execute("INSERT INTO bankinfo VALUES ('u1', 100, 'legacy-time', '1')")
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(create_blueprint(application=BankApplication(self.game, self.player), permission=lambda _: True))
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["_csrf_token"] = "csrf"
    def tearDown(self) -> None:
        self.temp.cleanup()
    def post(self, route: str, operation_id: str, **payload):
        return self.client.post(
            f"/api/v1/bank/{route}",
            headers={"Idempotency-Key": operation_id, "X-CSRF-Token": "csrf"},
            json={"user_id": "u1", **payload},
        )
if __name__ == "__main__":
    unittest.main()