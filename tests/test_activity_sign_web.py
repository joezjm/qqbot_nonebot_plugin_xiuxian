from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot
from flask import Flask

nonebot.init()

from nonebot_plugin_xiuxian_2.adapters.web.blueprints.activity import create_blueprint
from nonebot_plugin_xiuxian_2.features.activity.application import ActivityApplication
from nonebot_plugin_xiuxian_2.features.activity.manifest import FEATURE
from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_event_receipts,
    apply_activity_state_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class ActivitySignWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            apply_activity_event_receipts(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute("INSERT INTO user_xiuxian VALUES('u1',10)")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _client(self, *, permission=None, application=None):
        web = Flask(__name__)
        web.secret_key = "test"
        web.register_blueprint(
            create_blueprint(
                application=application or ActivityApplication(self.database),
                permission=permission or (lambda required: required in {"user", "admin"}),
            )
        )
        client = web.test_client()
        with client.session_transaction() as session:
            session["_csrf_token"] = "csrf"
        return client

    @staticmethod
    def _headers(operation_id: str = "sign-1") -> dict[str, str]:
        return {"Idempotency-Key": operation_id, "X-CSRF-Token": "csrf"}


if __name__ == "__main__":
    unittest.main()
