from __future__ import annotations

import tempfile
import unittest
import importlib
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.compensation.transaction_service import (
    RewardClaimService,
)
from tests.test_db_backend import db_backend


def test_reward_facade_defers_reward_service_construction():
    rewards = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.package_reward.grants"
    )
    assert rewards._reward_service_instance is None


def test_reward_facade_uses_lazy_singleton_wrapper():
    source = Path(
        "nonebot_plugin_xiuxian_2/features/package_reward/grants.py"
    ).read_text(encoding="utf-8")
    assert "_reward_service_instance = None" in source
    assert "def _reward_service()" in source
    assert "return _reward_service().grant_reward(" in source
    assert "reward_service = RewardService()" not in source


def test_reward_items_use_feature_owned_inventory_writer():
    source = Path(
        "nonebot_plugin_xiuxian_2/features/package_reward/grants.py"
    ).read_text(encoding="utf-8")
    assert "PlayerInventoryApplication" in source
    assert "self.inventory_application.grant_item(" in source
    assert "self.sql_message.send_back(" not in source


def test_reward_service_defers_legacy_connection_and_item_catalog():
    rewards = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.package_reward.grants"
    )
    economy = SimpleNamespace(
        grant_stone=lambda user_id, amount: SimpleNamespace(
            succeeded=True, applied=amount
        )
    )
    inventory = SimpleNamespace()
    boss_integral = SimpleNamespace()

    with patch.object(rewards, "XiuxianDateManage") as legacy_db, patch.object(
        rewards, "Items"
    ) as item_catalog, patch.object(
        rewards, "safe_log_economy_change", return_value=0
    ):
        service = rewards.RewardService(
            economy_application=economy,
            inventory_application=inventory,
            boss_integral_application=boss_integral,
        )
        assert legacy_db.call_count == 0
        assert item_catalog.call_count == 0
        result = service.grant_reward("u", {"stone": 3}, "lazy-test")

    assert result["granted"]["stone"] == 3
    assert legacy_db.call_count == 0
    assert item_catalog.call_count == 0


class RewardClaimServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "reward.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("u1", 100))
        self.service = RewardClaimService(self.database, max_goods_num=999)
        self.items = [
            {"type": "stone", "id": "stone", "name": "灵石", "quantity": 50},
            {"type": "功法", "id": 101, "name": "太玄经", "quantity": 2},
        ]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
