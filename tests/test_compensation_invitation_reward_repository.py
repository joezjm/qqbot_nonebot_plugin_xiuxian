from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.compensation.invitation_repository import InvitationRewardClaimSqlRepository
from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_invitation_definition_schema,
    apply_compensation_invitation_reward_schema,
    apply_compensation_invitation_snapshot_migration,
)
from tests.test_db_backend import db_backend


class InvitationRewardRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        self.rewards = {
            "1": [{"type": "stone", "id": "stone", "name": "灵石", "quantity": 50}],
            "3": [{"type": "道具", "id": 101, "name": "邀请令", "quantity": 2}],
        }
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES(?,?)", ("u1", 10))
            conn.execute(
                "SELECT 1"


            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_compensation_invitation_reward_schema(uow)
            apply_compensation_invitation_definition_schema(uow)
            apply_compensation_invitation_snapshot_migration(
                uow,
                Path(self.temp.name) / "invitation_records.json",
                Path(self.temp.name) / "invitation_claimed.json",
                Path(self.temp.name) / "invitation_rewards.json",
            )
        self.repository = InvitationRewardClaimSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
