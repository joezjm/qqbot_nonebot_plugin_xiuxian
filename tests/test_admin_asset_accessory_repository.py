from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.accessory_repository import AdminAccessorySqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.application import AdminAssetApplication
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_accessory_operations, apply_admin_stone_adjustment
from tests.test_db_backend import db_backend


class AdminAccessoryRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.game = self.root / "game.db"
        self.player = self.root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',100)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_admin_stone_adjustment(uow)
            apply_admin_accessory_operations(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            pass
        self.repo = AdminAccessorySqlRepository(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def _accessory(uid: str, *, item_id: int = 7, quality: int = 3, name: str = "灵玉") -> dict:
        return {"uid": uid, "item_id": item_id, "quality": quality, "name": name}

    @staticmethod
    def _factory(start: int = 1):
        next_uid = start

        def create() -> dict:
            nonlocal next_uid
            result = AdminAccessoryRepositoryTests._accessory(f"new-{next_uid}")
            next_uid += 1
            return result

        return create


    def test_cas_capacity_invalid_state_user_and_factory_uid(self) -> None:
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "INSERT INTO player_accessory(user_id,equipped,bag) VALUES(?,?,?)",
                ("u", "{}", json.dumps([self._accessory("owned-1"), self._accessory("owned-2")])),
            )
        stale = self.repo.snapshot("u")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "UPDATE player_accessory SET bag=? WHERE user_id='u'",
                (json.dumps([self._accessory("owned-1"), self._accessory("owned-2"), self._accessory("owned-3")]),),
            )
        stale_result = self.repo.grant(
            "stale", "admin", "u", 7, "灵玉", 3, 1,
            stale.equipped, stale.bag, 10, self._factory(),
        )
        self.assertEqual(stale_result.status, "state_changed")

        current = self.repo.snapshot("u")
        full = self.repo.grant(
            "full", "admin", "u", 7, "灵玉", 3, 1,
            current.equipped, current.bag, 3, self._factory(),
        )
        self.assertEqual(full.status, "inventory_full")
        self.assertEqual(
            self.repo.grant(
                "missing-user", "admin", "absent", 7, "灵玉", 3, 1,
                {}, [], 10, self._factory(),
            ).status,
            "user_missing",
        )
        invalid_factory_result = self.repo.grant(
            "invalid-factory", "admin", "u", 7, "灵玉", 3, 1,
            current.equipped, current.bag, 10, lambda: self._accessory("owned-1"),
        )
        self.assertEqual(invalid_factory_result.status, "invalid_plan")

        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "UPDATE player_accessory SET bag=? WHERE user_id='u'",
                (json.dumps([self._accessory("duplicate"), self._accessory("duplicate")]),),
            )
        invalid_snapshot = self.repo.snapshot("u")
        invalid_result = self.repo.grant(
            "invalid-state", "admin", "u", 7, "灵玉", 3, 1,
            invalid_snapshot.equipped, invalid_snapshot.bag, 10, self._factory(),
        )
        self.assertEqual(invalid_result.status, "invalid_state")


    def test_application_passes_quality_capacity_and_factory_to_repository(self) -> None:
        app = AdminAssetApplication(self.game)
        outcome = app.adjust_accessory(
            operation_id="application-grant",
            operator_id="admin",
            user_id="u",
            action="grant",
            item_id=7,
            item_name="灵玉",
            quantity=1,
            player_database=self.player,
            quality=5,
            max_accessories=9,
            create_accessory=lambda: self._accessory("application-uid", quality=5),
        )

        self.assertEqual((outcome.status, outcome.ok), ("granted", True))
        self.assertEqual(outcome.data["accessories"][0]["quality"], 5)
        self.assertEqual(self.repo.snapshot("u").bag[0]["uid"], "application-uid")


if __name__ == "__main__":
    unittest.main()
