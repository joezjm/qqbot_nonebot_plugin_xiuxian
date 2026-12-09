from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.compensation.transaction_service import (
    CompensationDefinitionConflict,
    CompensationDefinitionService,
)
from nonebot_plugin_xiuxian_2.features.compensation.presentation import common as compensation_common
from nonebot_plugin_xiuxian_2.features.compensation.transaction_service import (
    RewardClaimService,
)
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_definition_schema,
    apply_compensation_reward_claim_schema,
)
from nonebot_plugin_xiuxian_2.features.compensation.application import (
    CompensationApplication,
)
from nonebot_plugin_xiuxian_2.features.compensation.definition_repository import (
    CompensationDefinitionSqlRepository,
)


def test_compensation_facade_does_not_construct_legacy_reward_claim_service() -> None:
    assert not hasattr(compensation_common, "_reward_claim_service")
    assert not hasattr(compensation_common, "_reward_claim_service_instance")


def test_compensation_facade_defers_definition_service_construction() -> None:
    assert compensation_common._compensation_definition_service_instance is None


class CompensationDefinitionServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.database = root / "compensation.db"
        self.definitions_path = root / "compensation_records.json"
        self.claims_path = root / "claimed_records.json"
        self.write_legacy(
            {
                "C1": {
                    "items": [
                        {
                            "type": "stone",
                            "id": "stone",
                            "name": "灵石",
                            "quantity": 50,
                        }
                    ],
                    "reason": "维护补偿",
                    "start_time": None,
                    "expire_time": "无限",
                }
            },
            {"u1": ["C1"]},
        )
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s)",
                (("u1", 100), ("u2", 200)),
            )
            conn.execute(
                "SELECT 1"


            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_platform_schema(uow)
            apply_compensation_reward_claim_schema(uow)
            apply_compensation_definition_schema(
                uow,
                self.definitions_path,
                self.claims_path,
                occurred_at="2026-07-14 09:00:00",
            )
        self.service = CompensationDefinitionService(
            self.database, self.definitions_path, self.claims_path
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_legacy(self, definitions, claims) -> None:
        self.definitions_path.write_text(
            json.dumps(definitions, ensure_ascii=False), encoding="utf-8"
        )
        self.claims_path.write_text(
            json.dumps(claims, ensure_ascii=False), encoding="utf-8"
        )

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
