from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.accessory_package.application import AccessoryPackageApplication
from nonebot_plugin_xiuxian_2.features.accessory_package.attached_migrations import (
    apply_attached_player_accessory,
    apply_attached_player_accessory_operations,
)
from nonebot_plugin_xiuxian_2.features.accessory_package.migrations import apply_accessory_package
from nonebot_plugin_xiuxian_2.features.accessory_package.schemas import AccessoryPackageRequest
from nonebot_plugin_xiuxian_2.features.package_reward.domain import PackageReward
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.attached_uow import AttachedDatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.inventory import read_inventory_rows
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class AccessoryPackageReadReuseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.game = Path(self.directory.name) / "game.db"
        self.player = Path(self.directory.name) / "player.db"
        with mysql_client.connect(self.game) as connection:
            pass
        with DatabaseUnitOfWork(self.game) as uow:
            apply_platform_schema(uow)
            apply_accessory_package(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_platform_schema(uow)
        with AttachedDatabaseUnitOfWork(self.game, attachments={"player_data": self.player}) as uow:
            apply_attached_player_accessory(uow)
            apply_attached_player_accessory_operations(uow)
        self.application = AccessoryPackageApplication(self.game, self.player)

    def request(self, *, operation_id="op", rewards=None, max_goods_num=1000, accessory_limit=5):
        return AccessoryPackageRequest.build(
            operation_id=operation_id, user_id="u", package_id=3001, quantity=2,
            rewards=(PackageReward(4001, "reward", "item", 2),) if rewards is None else rewards,
            accessories=({"uid": "acc-1", "name": "ring"},),
            max_goods_num=max_goods_num, accessory_limit=accessory_limit,
        )

    def open(self, **kwargs):
        request = self.request(**kwargs)
        return self.application.open_package(
            operation_id=request.operation_id, user_id=request.user_id,
            package_id=request.package_id, quantity=request.quantity,
            rewards=request.rewards, accessories=request.accessories,
            max_goods_num=request.max_goods_num, accessory_limit=request.accessory_limit,
        )

    def row(self, sql, params=(), *, database=None):
        with mysql_client.connect(database or self.game) as connection:
            return connection.execute(sql, params).fetchone()


    def test_optional_ordinary_rewards_still_validate_and_accessories_are_required(self):
        for rewards in ((PackageReward(4001, "bad", "item", 0),), ()):
            with self.subTest(rewards=rewards), self.assertRaises(ValueError):
                AccessoryPackageRequest.build(operation_id="invalid", user_id="u", package_id=3001,
                    quantity=1, rewards=rewards, accessories=(), max_goods_num=1000, accessory_limit=5)
        with self.assertRaises(ValueError):
            self.request(rewards=(PackageReward(4001, "bad", "item", 0),))


