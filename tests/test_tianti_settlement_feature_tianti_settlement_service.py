from __future__ import annotations

import tempfile
import unittest
from tests import mysql_client
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.tianti_settlement.application import TiantiSettlementApplication
from nonebot_plugin_xiuxian_2.features.tianti_settlement.repository import TiantiSettlementSqlRepository
from nonebot_plugin_xiuxian_2.features.tianti_settlement.migrations import apply_tianti_settlement_operations


class _Repository:
    def __init__(self, status="settled"):
        self.status = status
        self.calls = 0

    def settle(self, operation_id, user_id, settled_at, *, sect_fairyland_level=0):
        self.calls += 1
        return {"status": self.status, "detail": {"real_gain": 10, "new_hp": 20}}


class _FlakyRepository(_Repository):
    def __init__(self):
        super().__init__()
        self.failed = True

    def settle(self, operation_id, user_id, settled_at, *, sect_fairyland_level=0):
        self.calls += 1
        if self.failed:
            self.failed = False
            raise RuntimeError("temporary player database failure")
        return {"status": "settled", "detail": {"real_gain": 5, "new_hp": 15}}


class _Profile:
    def default_data(self):
        return {
            "tianti_level": "one", "tianti_hp": 10, "last_settle_time": None,
            "medicine_last_time": None, "medicine_end_time": None,
            "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }

    def levels(self):
        return {"one": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 0}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in (row or {}).items() if value is not None})
        return data

    def cap(self, data):
        return 1000


class _FailOnceFinishLedger(OperationLedger):
    def __init__(self):
        super().__init__()
        self.fail_once = True

    def finish(self, uow, outcome):
        super().finish(uow, outcome)
        if self.fail_once:
            self.fail_once = False
            raise RuntimeError("simulated interruption before commit")


class TiantiSettlementApplicationTests(unittest.TestCase):
    def _setup_player_db(self, database):
        with DatabaseUnitOfWork(database, immediate=True) as uow:
            apply_platform_schema(uow)
            apply_tianti_settlement_operations(uow)
        with mysql_client.connect(database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO tianti_info VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("u", "one", "10", "2026-09-12 09:00:00", None, None, "0", "", "[]", "[]", "{}"),
            )


if __name__ == "__main__":
    unittest.main()
