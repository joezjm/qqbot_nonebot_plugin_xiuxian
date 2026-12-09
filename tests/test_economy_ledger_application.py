from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.economy_ledger.application import EconomyLedgerApplication
from nonebot_plugin_xiuxian_2.features.economy_ledger.repository import ECONOMY_LOG_FIELDS
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 10, 8, 12, 30, tzinfo=timezone.utc)


class EconomyLedgerApplicationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "game.db"

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _create_full_schema(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.execute("SELECT 1")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u1','一号'),('u2','二号'),('u3','三号')")
            uow.execute("INSERT INTO sects VALUES(10,'青云宗'),(20,'玄天宗')")

    def _insert(
        self,
        user_id: str,
        sect_id: int,
        source: str,
        action: str,
        stone_delta: int,
        exp_delta: int,
        item_delta: str,
        created_at: str,
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO economy_log(user_id,sect_id,source,action,stone_delta,exp_delta,"
                "sect_contribution_delta,sect_scale_delta,sect_materials_delta,item_delta,detail,"
                "trace_id,created_at) VALUES(?,?,?,?,?,?,0,0,0,?,'{}','t',?)",
                (user_id, sect_id, source, action, stone_delta, exp_delta, item_delta, created_at),
            )


if __name__ == "__main__":
    unittest.main()
