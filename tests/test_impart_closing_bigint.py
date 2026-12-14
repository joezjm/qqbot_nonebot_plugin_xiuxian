"""High-realm 虚神界出关 settlement must finish (原文件引擎 int64 boundary).

Production traceback (xiu2.log 12:12-17:43):

    UPDATE user_xiuxian SET exp=COALESCE(exp,0)+?,hp=?,mp=?,atk=?,power=?
    OverflowError: Python int too large to convert to legacy engine INTEGER

Trigger: a player whose 修为/战力 already exceeds int64 (stored REAL) produces a
derived ``power`` int outside int64.  The whole transaction aborted, so the
player could never leave 打坐 (type=4) and the settlement receipt was lost.

These cases use the real production repository with the deployed column
affinities (``user_xiuxian`` NUMERIC) and pin:

* normal and high-realm settlement both finish as ``applied``;
* the receipt returns the exact Python int reward (nothing is clamped);
* storage beyond int64 is legacy engine REAL (double) — the disclosed historic
  precision limit, not a silent clamp to int64;
* duplicate/retried requests replay the stored reward without granting again or
  consuming 祝福 twice;
* a conflicting operation id and a stale state change write nothing;
* a failing statement rolls the whole settlement back.
"""

from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.numeric import adapt_int_params
from nonebot_plugin_xiuxian_2.features.impart_pk.closing_settlement_repository import (
    ImpartClosingSettlementSqlRepository,
)

SETTLEMENT_FIELDS = ("虚神界闭关时长", "虚神界闭关修为", "虚神界闭关祝福时长")
HUGE_EXP = 10**25 + 7
HUGE_GAIN = 10**22 + 9
HUGE_POWER = 10**25 + 12345


def _statistics_ddl() -> str:
    columns = ",".join(f'"{field}" INTEGER DEFAULT 0' for field in SETTLEMENT_FIELDS)
    return "SELECT 1"


class ClosingSettlementBigIntegerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.impart, self.player = (
            root / "game.db",
            root / "impart.db",
            root / "player.db",
        )
        with mysql_client.connect(self.game) as connection:
            # Production affinity: exp/power are NUMERIC, not INTEGER.
            connection.execute(
                "SELECT 1"

            )
            connection.execute(
                "SELECT 1"

            )
            connection.execute(
                "SELECT 1"


            )
        with mysql_client.connect(self.impart) as connection:
            connection.execute(
                "SELECT 1"
            )
        with mysql_client.connect(self.player) as connection:
            connection.execute(_statistics_ddl())
        self.repository = ImpartClosingSettlementSqlRepository(
            self.game, self.impart, self.player
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    # --- fixtures ---------------------------------------------------------
    def seed(self, *, exp, power, exp_day=30) -> None:
        with mysql_client.connect(self.game) as connection:
            # Mirror the app: oversized ints reach the driver through the shared
            # adapter, which is what leaves them stored as REAL in NUMERIC columns.
            connection.execute(
                "INSERT INTO user_xiuxian(user_id,exp,hp,mp,atk,power)"
                " VALUES(?,?,?,?,?,?)",
                adapt_int_params(("u", exp, 1, 2, 3, power)),
            )
            connection.execute("INSERT INTO user_cd VALUES('u',4,'start',NULL)")
        with mysql_client.connect(self.impart) as connection:
            connection.execute("INSERT INTO xiuxian_impart VALUES('u',?)", (exp_day,))

    def settle(self, operation_id="op", *, user="u", create_time="start",
               exp, exp_day=30, gain=20, cost=10, minutes=60, hp=40, mp=50,
               atk=6, power=999):
        return self.repository.settle(
            operation_id, user, create_time, exp, exp_day, gain, cost, minutes,
            hp, mp, atk, power,
        )

    def user_row(self) -> tuple:
        with mysql_client.connect(self.game) as connection:
            return connection.execute(
                "SELECT typeof(exp),exp,typeof(power),power,hp,mp,atk"
                " FROM user_xiuxian WHERE user_id='u'"
            ).fetchone()

    def cd_type(self) -> int:
        with mysql_client.connect(self.game) as connection:
            return connection.execute(
                "SELECT type FROM user_cd WHERE user_id='u'"
            ).fetchone()[0]

    def blessing(self) -> int:
        with mysql_client.connect(self.impart) as connection:
            return connection.execute(
                "SELECT exp_day FROM xiuxian_impart WHERE user_id='u'"
            ).fetchone()[0]

    def statistics(self):
        with mysql_client.connect(self.player) as connection:
            row = connection.execute(
                "SELECT " + ",".join(f'"{f}"' for f in SETTLEMENT_FIELDS)
                + " FROM statistics WHERE user_id='u'"
            ).fetchone()
        return None if row is None else tuple(row)

    # --- cases ------------------------------------------------------------


if __name__ == "__main__":
    unittest.main()
