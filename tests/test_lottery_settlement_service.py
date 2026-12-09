from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    LotterySettlementService,
)
from tests.test_db_backend import db_backend


class LotterySettlementServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "lottery.db"
        self.legacy_path = Path(self.temp.name) / "lottery_pool.json"
        self.write_legacy()
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s)",
                (
                    ("u1", "道友一", 100),
                    ("u2", "道友二", 200),
                    ("u3", "道友三", 300),
                ),
            )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_legacy(self, *, pool=0, participants=(), last_winner=None) -> None:
        self.legacy_path.write_text(
            json.dumps(
                {
                    "pool": pool,
                    "participants": list(participants),
                    "last_winner": last_winner,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def service(self, numbers) -> LotterySettlementService:
        number_iter = iter(numbers)
        return LotterySettlementService(
            self.database,
            self.legacy_path,
            randint=lambda lower, upper: next(number_iter),
        )

    def settle(
        self,
        service,
        operation_id,
        user_id="u1",
        business_date="2026-07-14",
        deposit=1_000_000,
    ):
        return service.settle(
            operation_id,
            user_id,
            f"fallback-{user_id}",
            business_date,
            deposit=deposit,
            occurred_at=f"{business_date} 08:30:00",
        )

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
