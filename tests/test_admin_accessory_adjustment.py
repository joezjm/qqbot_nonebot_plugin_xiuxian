from __future__ import annotations

import json
import importlib
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminAccessoryAdjustmentService,
)
from tests.test_db_backend import db_backend


def test_admin_facade_defers_accessory_service_construction():
    admin = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.admin.presentation.admin_commands"
    )
    assert admin.admin_asset_application is not None
    assert "_admin_accessory_adjustment_service_instance" not in vars(admin)
    assert "_admin_accessory_batch_adjustment_service_instance" not in vars(admin)


def test_admin_accessory_commands_use_feature_owned_dual_database_services():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    ).read_text(encoding="utf-8")
    assert "get_paths().game_db" in source
    assert "get_paths().player_db" in source
    assert "admin_asset_application.adjust_accessory(" in source
    assert "admin_asset_application.grant_accessory_batch(" in source
    assert "admin_asset_application.destroy_accessory_batch(" in source
    assert "admin_accessory_adjustment_service.grant(" not in source
    assert "admin_accessory_adjustment_service.destroy(" not in source


class AdminAccessoryAdjustmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game_database = root / "game.db"
        self.player_database = root / "player.db"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("INSERT INTO user_xiuxian(user_id) VALUES('u')")
        self.equipped = {"项链": self.accessory("equipped", 10)}
        self.bag = [
            self.accessory("old", 10),
            self.accessory("other", 11, name="其他饰品"),
        ]
        with db_backend.transaction(self.player_database) as conn:
            conn.execute(
                "INSERT INTO player_accessory VALUES(%s,%s,%s)",
                (
                    "u",
                    json.dumps(self.equipped, ensure_ascii=False),
                    json.dumps(self.bag, ensure_ascii=False),
                ),
            )
        self.service = AdminAccessoryAdjustmentService(
            self.game_database, self.player_database
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    @staticmethod
    def accessory(uid, item_id=10, quality=3, name="测试饰品"):
        return {
            "uid": uid,
            "item_id": item_id,
            "name": name,
            "part": "项链",
            "set_type": "测试",
            "quality": quality,
            "affixes": [],
            "locked_affixes": [],
            "wash_count": 0,
        }

    def read_state(self):
        with db_backend.connection(self.player_database) as conn:
            row = conn.execute(
                "SELECT equipped,bag FROM player_accessory WHERE user_id=%s", ("u",)
            ).fetchone()
            return json.loads(row[0]), json.loads(row[1])

    def grant(self, operation="grant", **changes):
        generated = iter(
            [self.accessory("new-1"), self.accessory("new-2")]
        )
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_id="u",
            item_id=10,
            item_name="测试饰品",
            quality=3,
            quantity=2,
            expected_equipped=self.equipped,
            expected_bag=self.bag,
            max_accessories=10,
            create_accessory=lambda: next(generated),
            target_name="道友",
        )
        values.update(changes)
        return self.service.grant(**values)

    def destroy(self, operation="destroy", **changes):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_id="u",
            item_id=10,
            item_name="测试饰品",
            quantity=3,
            expected_equipped=self.equipped,
            expected_bag=self.bag,
            target_name="道友",
        )
        values.update(changes)
        return self.service.destroy(**values)


if __name__ == "__main__":
    unittest.main()
