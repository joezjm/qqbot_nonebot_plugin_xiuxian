from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.compensation.application import CompensationApplication
from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_definition_schema,
    apply_compensation_reward_claim_schema,
    apply_compensation_reward_catalog_schema,
)
from nonebot_plugin_xiuxian_2.features.compensation.reward_claim_repository import CompensationRewardClaimSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class CompensationRewardDefinitionRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="compensation-reward-definitions-")
        self.root = Path(self.temp.name)
        self.database = self.root / "game.db"
        self.gift_definitions = self.root / "gift.json"
        self.gift_claims = self.root / "gift-claims.json"
        self.redeem_definitions = self.root / "redeem.json"
        self.redeem_claims = self.root / "redeem-claims.json"
        self.compensation_definitions = self.root / "compensation.json"
        self.compensation_claims = self.root / "compensation-claims.json"
        self.compensation_definitions.write_text(
            json.dumps({"C1": {"items": [], "reason": "maintenance"}}),
            encoding="utf-8",
        )
        self.compensation_claims.write_text(
            json.dumps({"u1": ["C1"], "u2": ["C1"]}), encoding="utf-8"
        )
        self.gift_definitions.write_text(
            json.dumps({"G1": {"items": [], "reason": "old gift"}}),
            encoding="utf-8",
        )
        self.gift_claims.write_text(
            json.dumps({"u1": ["G1"], "u2": ["G1"]}), encoding="utf-8"
        )
        self.redeem_definitions.write_text(
            json.dumps(
                {
                    "R1": {
                        "items": [{"type": "stone", "id": "stone", "name": "灵石", "quantity": 5}],
                        "usage_limit": 5,
                        "used_count": 3,
                    }
                }
            ),
            encoding="utf-8",
        )
        self.redeem_claims.write_text(
            json.dumps({"u1": ["R1"], "u3": ["R1"]}), encoding="utf-8"
        )
        self.migrate()
        self.application = CompensationApplication(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def migrate(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            apply_compensation_reward_claim_schema(uow)
            OperationLedger().ensure_schema(uow)
            apply_compensation_definition_schema(
                uow,
                self.compensation_definitions,
                self.compensation_claims,
                occurred_at="2026-10-02 12:00:00",
            )
            apply_compensation_reward_catalog_schema(
                uow,
                self.gift_definitions,
                self.gift_claims,
                self.redeem_definitions,
                self.redeem_claims,
                occurred_at="2026-10-02 12:00:00",
            )


    def scalar(self, sql: str, params: tuple = ()) -> int:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return int(uow.execute(sql, params).fetchone()[0])


if __name__ == "__main__":
    unittest.main()
