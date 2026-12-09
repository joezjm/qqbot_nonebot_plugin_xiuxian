from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.compensation.application import CompensationApplication
from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_reward_claim_schema,
    apply_compensation_reward_catalog_schema,
)
from nonebot_plugin_xiuxian_2.features.compensation.reward_claim_repository import CompensationRewardClaimSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.compensation.presentation import common as compensation_common


class CompensationRewardClaimDeleteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="compensation-claim-delete-")
        self.root = Path(self.temp.name)
        self.database = self.root / "game.db"
        self.catalog_snapshots = [self.root / f"snapshot-{index}.json" for index in range(4)]
        for path in self.catalog_snapshots:
            path.write_text("{}", encoding="utf-8")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_compensation_reward_claim_schema(uow)
            OperationLedger().ensure_schema(uow)
            apply_compensation_reward_catalog_schema(
                uow,
                *self.catalog_snapshots,
                occurred_at="2026-10-02 12:00:00",
            )
        self.repository = CompensationRewardClaimSqlRepository(self.database, 0)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def seed(self) -> None:
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            uow.executemany(
                "INSERT INTO compensation_reward_definitions("
                "reward_type,record_id,version,record_json,created_at,updated_at) "
                "VALUES('礼包',?,1,'{}','2026-10-02','2026-10-02')",
                (("G1",), ("G2",)),
            )
            uow.executemany(
                "INSERT INTO reward_claims(reward_type,record_id,user_id) VALUES(?,?,?)",
                (
                    ("礼包", "G1", "u1"),
                    ("礼包", "G1", "u2"),
                    ("礼包", "G2", "u1"),
                    ("兑换码", "G1", "u1"),
                ),
            )
            uow.executemany(
                "INSERT INTO reward_claim_counters(reward_type,record_id,baseline_count) VALUES(?,?,?)",
                (("礼包", "G1", 7), ("礼包", "G2", 3), ("兑换码", "G1", 4)),
            )

    def scalar(self, sql: str, params: tuple = ()) -> int:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return int(uow.execute(sql, params).fetchone()[0])


if __name__ == "__main__":
    unittest.main()
