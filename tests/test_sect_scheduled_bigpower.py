"""Scheduled sect materials must survive a >int64 combat power.

Production traceback (xiu2.log 11:00 / 12:00 ``materialsupdate_``):

    UPDATE sects SET sect_materials=...,combat_power=? WHERE sect_id=?
    OverflowError: Python int too large to convert to legacy engine INTEGER

High-realm sects sum member ``power`` values that already exceed int64, so the
statement aborted and the whole scheduled grant (materials included) was lost.

These cases drive the production path (``SectApplication`` →
``SectScheduledMaterialSqlRepository``) with the deployed NUMERIC affinities and
pin: int64-range grants stay exact INTEGER, new >int64 grants preserve the
computed total as ASCII BLOB, historical REAL receipts keep their stored value,
and replays stay idempotent. Member power already stored as REAL retains the
legacy integer conversion; this does not recover precision lost in old data.
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.numeric import adapt_int_params
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication

HUGE_POWER = 10**25 + 6


class ScheduledMaterialBigPowerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect-bigpower.db"
        with mysql_client.connect(self.database) as connection:
            # Production affinity: NUMERIC, not INTEGER.
            connection.execute(
                "SELECT 1"

            )
            connection.execute(
                "SELECT 1"

            )
            connection.execute(
                "SELECT 1"


            )
            connection.execute("INSERT INTO sects VALUES(1,'owner',120,50,1)")
            connection.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?)",
                (
                    ("owner", 1, adapt_int_params(10**25)[0]),
                    ("member", 1, 6),
                ),
            )
        self.service = SectApplication(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def sect_row(self) -> tuple:
        with mysql_client.connect(self.database) as connection:
            return tuple(
                connection.execute(
                    "SELECT typeof(sect_materials),sect_materials,"
                    "typeof(combat_power),combat_power FROM sects WHERE sect_id=1"
                ).fetchone()
            )

    def receipt(self) -> tuple:
        with mysql_client.connect(self.database) as connection:
            return connection.execute(
                "SELECT materials,combat_power FROM sect_scheduled_material_grants"
                " WHERE grant_key='sect-materials:2026-11-08' AND sect_id=1"
            ).fetchone()

    def stored_power_total(self) -> int:
        """Historical SQL SUM rounds away the small member."""
        with mysql_client.connect(self.database) as connection:
            total = connection.execute(
                "SELECT COALESCE(SUM(power),0) FROM user_xiuxian WHERE sect_id=1"
            ).fetchone()[0]
        return int(total)


if __name__ == "__main__":
    unittest.main()
