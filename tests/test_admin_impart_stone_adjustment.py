from __future__ import annotations

import json
import importlib
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminImpartStoneAdjustmentService,
)
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_impart_stone_operations
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def test_admin_facade_no_longer_constructs_legacy_impart_stone_services():
    admin = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.admin.presentation.admin_commands"
    )
    assert not hasattr(admin, "_admin_impart_stone_adjustment_service_instance")
    assert not hasattr(admin, "_admin_impart_stone_batch_adjustment_service_instance")


def test_admin_impart_stone_commands_use_feature_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    ).read_text(encoding="utf-8")
    assert "_admin_impart_stone_adjustment_service_instance" not in source
    assert "_admin_impart_stone_batch_adjustment_service_instance" not in source
    assert "def _admin_impart_stone_adjustment_service(" not in source
    assert "def _admin_impart_stone_batch_adjustment_service(" not in source
    assert "get_paths().impart_db" in source
    assert "admin_asset_application.adjust_impart_stone(" in source
    assert "admin_asset_application.adjust_impart_stone_batch(" in source
    batch_handler = source[
        source.index("async def ccll_command_") : source.index("@adjust_exp_command.handle")
    ]
    assert "get_all_user_id()" not in batch_handler
    single_handler = source[
        source.index("async def ccll_command_") : source.index("@adjust_exp_command.handle")
    ]
    assert 'snapshot.status == "precision_unavailable"' in single_handler
    assert "elif result.succeeded:" in single_handler


class AdminImpartStoneAdjustmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game_database = root / "game.db"
        self.impart_database = root / "impart.db"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u')")
        with db_backend.transaction(self.impart_database) as conn:
            conn.execute("INSERT INTO xiuxian_impart VALUES('u',5)")
        with DatabaseUnitOfWork(self.game_database) as uow:
            apply_admin_impart_stone_operations(uow)
            apply_impart_exact_crystal_game_receipts(uow)
        with DatabaseUnitOfWork(self.impart_database) as uow:
            apply_impart_exact_crystal_balances(uow)
        self.service = AdminImpartStoneAdjustmentService(
            self.game_database, self.impart_database
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def stone(self):
        with db_backend.connection(self.impart_database) as conn:
            row = conn.execute(
                "SELECT stone_num FROM xiuxian_impart WHERE user_id='u'"
            ).fetchone()
            return int(row[0]) if row else None

    def adjust(self, operation="adjust", **changes):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_id="u",
            expected_stone=5,
            requested_delta=3,
            target_name="道友",
        )
        values.update(changes)
        return self.service.adjust(**values)


if __name__ == "__main__":
    unittest.main()
