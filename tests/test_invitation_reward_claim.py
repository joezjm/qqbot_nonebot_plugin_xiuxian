import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.compensation.transaction_service import (
    InvitationRewardClaimService,
)
from tests.test_db_backend import db_backend


def test_invitation_facade_uses_feature_application_without_legacy_service_construction():
    invitation = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.compensation.presentation.invitation"
    )
    assert not hasattr(invitation, "_invitation_reward_service_instance")


def test_invitation_facade_uses_lazy_game_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/compensation/presentation/invitation.py'
    ).read_text(encoding="utf-8")
    assert "_compensation_application().invitation_claimed_thresholds(" in source
    assert "_compensation_application().invitation_get_result(" in source
    assert "_compensation_application().invitation_claim(" in source
    assert "load_invitation_records" not in source
    assert "load_invitation_rewards" not in source
    assert "load_claimed_records" not in source
    assert "INVITATION_DATA_PATH.mkdir" not in source
    assert "InvitationRewardClaimService" not in source
    assert "getattr(_invitation_reward_service()," not in source


class InvitationRewardClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("u1", 10))
            conn.execute(
                "SELECT 1"


            )
        self.service = InvitationRewardClaimService(self.database)
        self.rewards = {
            "1": [{"type": "stone", "id": "stone", "name": "灵石", "quantity": 50}],
            "3": [{"type": "道具", "id": 101, "name": "邀请令", "quantity": 2}],
            "5": [{"type": "stone", "id": "stone", "name": "灵石", "quantity": 100}],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def claim(self, operation_id="op-1", **changes):
        args = dict(
            operation_id=operation_id,
            user_id="u1",
            invited_user_ids=["a", "b", "c"],
            rewards_by_threshold=self.rewards,
            requested_thresholds=[1, 3, 5],
            legacy_claimed_thresholds=[],
            max_goods_num=1000,
        )
        args.update(changes)
        return self.service.claim(**args)

    def snapshot(self):
        with db_backend.connection(self.database) as conn:
            stone = conn.execute(
                "SELECT stone FROM user_xiuxian WHERE user_id='u1'"
            ).fetchone()[0]
            item = conn.execute(
                "SELECT goods_num FROM back WHERE user_id='u1' AND goods_id=101"
            ).fetchone()
            claims = conn.execute(
                "SELECT threshold,source FROM invitation_reward_claims "
                "WHERE user_id='u1' ORDER BY threshold"
            ).fetchall() if conn.table_exists("invitation_reward_claims") else []
            operations = conn.execute(
                "SELECT COUNT(*) FROM invitation_reward_operations"
            ).fetchone()[0] if conn.table_exists("invitation_reward_operations") else 0
        return int(stone), int(item[0]) if item else 0, [tuple(row) for row in claims], int(operations)


if __name__ == "__main__":
    unittest.main()
