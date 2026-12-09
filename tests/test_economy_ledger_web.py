from __future__ import annotations

import csv
import io
from tests import mysql_client
import tempfile
import unittest

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.adapters.web.app import create_app
from nonebot_plugin_xiuxian_2.adapters.web.economy_ledger_csv import build_csv_response
from nonebot_plugin_xiuxian_2.bootstrap import build_runtime_context
from nonebot_plugin_xiuxian_2.features.economy_ledger.repository import ECONOMY_LOG_FIELDS
from nonebot_plugin_xiuxian_2.adapters.web.access import WebPermission, resolve_endpoint_permission


class EconomyLedgerWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        context = build_runtime_context(data_dir=self.directory.name)
        self.database = context.database.path("game_db")
        with mysql_client.connect(self.database) as connection:
            connection.execute(
                "SELECT 1"


            )
            connection.executemany(
                """INSERT INTO economy_log (
                    id, user_id, sect_id, source, action, stone_delta, exp_delta,
                    sect_contribution_delta, sect_scale_delta, sect_materials_delta,
                    item_delta, detail, trace_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    (1, "u1", "s1", "quest", "claim", 50, 4, 0, 0, 0, "[]", "{}", "t1", "2026-01-01 10:00:00"),
                    (2, "u2", "s1", "shop", "buy", -20, 0, 0, 0, 0, "[{\"item\":\"x\"}]", "{}", "t2", "2026-01-02 10:00:00"),
                ),
            )
        self.app = create_app(context=context)
        self.client = self.app.test_client()
        self.admin = {"X-Role": "admin"}

    def tearDown(self) -> None:
        self.directory.cleanup()


class EconomyLedgerLegacyPermissionTests(unittest.TestCase):
    def test_default_wsgi_blueprint_endpoints_are_declared_as_read(self) -> None:
        for endpoint in (
            "economy_logs.page",
            "economy_logs.query",
            "economy_logs.export_csv",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    WebPermission.READ,
                    resolve_endpoint_permission(endpoint, "GET"),
                )


if __name__ == "__main__":
    unittest.main()
