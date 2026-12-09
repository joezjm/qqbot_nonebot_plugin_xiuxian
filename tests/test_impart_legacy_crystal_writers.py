from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from threading import RLock
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.legacy_crystal_repository import LegacyCrystalSqlRepository
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_base_schema, apply_impart_exact_crystal_balances


class LegacyCrystalWriterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.impart = Path(self.temp.name) / "impart.db"
        self.game = Path(self.temp.name) / "xiuxian.db"
        with DatabaseUnitOfWork(self.impart) as uow:
            apply_impart_base_schema(uow)
            uow.executemany(
                "INSERT INTO xiuxian_impart(user_id,stone_num) VALUES(?,?)",
                [("actor", 250), ("actor", 250), ("other", 300)],
            )
            apply_impart_exact_crystal_balances(uow)
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "SELECT 1"

            )
        self.repo = LegacyCrystalSqlRepository(self.impart, self.game)

    def snapshot(self):
        result = []
        for database in (self.game, self.impart):
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                result.append(list(uow.connection.iterdump()))
        return result

    def balance(self, uid):
        with DatabaseUnitOfWork(self.impart, read_only=True) as uow:
            return [int(row["stone_num_exact"]) for row in uow.query_all(
                "SELECT stone_num_exact FROM xiuxian_impart WHERE user_id=? ORDER BY rowid", (uid,)
            )]

    def corrupt(self, *, real=False):
        with DatabaseUnitOfWork(self.impart) as uow:
            uow.execute("DROP TRIGGER impart_crystal_exact_write_guard")
            if real:
                uow.execute(
                    "UPDATE xiuxian_impart SET stone_num=CAST(? AS REAL),stone_num_exact=NULL "
                    "WHERE user_id='other'", (float(2**63),),
                )
            else:
                uow.execute(
                    "UPDATE xiuxian_impart SET stone_num=249,stone_num_exact='249' "
                    "WHERE rowid=(SELECT MIN(rowid) FROM xiuxian_impart WHERE user_id='actor')"
                )
            apply_impart_exact_crystal_balances(uow)


if __name__ == "__main__":
    unittest.main()
