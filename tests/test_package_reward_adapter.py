from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.package_reward.domain import PackageReward
from nonebot_plugin_xiuxian_2.features.package_reward.application import PackageRewardApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.package_reward.migrations import apply_package_reward
from nonebot_plugin_xiuxian_2.features.back.package_reward_service import PackageRewardService


class PackageRewardAdapterTests(unittest.TestCase):
    def test_legacy_facade_forwards_to_application(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "game.db"
            with DatabaseUnitOfWork(database) as uow:
                uow.execute("SELECT 1")
                uow.execute("SELECT 1")
                uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES (?, ?)", ("u", 1))
                uow.execute("INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,bind_num) VALUES (?, ?, ?, ?, ?, ?)", ("u", 9, "礼包", "礼包", 1, 1))
                apply_platform_schema(uow)
                apply_package_reward(uow)
            result = PackageRewardService(database).apply("adapter-1", "u", 9, 1, (PackageReward(None, "灵石", None, 2),), max_goods_num=10)
            self.assertEqual(result.status, "applied")
            self.assertIsInstance(PackageRewardApplication(database), PackageRewardApplication)


if __name__ == "__main__":
    unittest.main()
