from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.accessory_batch_repository import AdminAccessoryBatchSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import (
    apply_admin_accessory_batch,
    apply_admin_accessory_operations,
    apply_admin_stone_adjustment,
)


class AdminAccessoryBatchRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.executemany(
                "INSERT INTO user_xiuxian(user_id) VALUES(?)",
                (("a",), ("b",), ("c",)),
            )
            apply_admin_stone_adjustment(uow)
            apply_admin_accessory_operations(uow)
            apply_admin_accessory_batch(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            pass
        self.repository = AdminAccessoryBatchSqlRepository(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    @staticmethod
    def accessory(uid: str) -> dict:
        return {
            "uid": uid,
            "item_id": 10,
            "name": "测试饰品",
            "part": "项链",
            "set_type": "测试",
            "quality": 3,
            "affixes": [],
            "locked_affixes": [],
            "wash_count": 0,
        }

    def bag(self, user_id: str) -> list[dict]:
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            row = uow.query_one(
                "SELECT bag FROM player_accessory WHERE user_id=?", (user_id,)
            )
        return json.loads(row["bag"]) if row is not None else []

    def grant(self, operation_id: str, user_ids, create_accessory, **kwargs):
        return self.repository.grant(
            operation_id,
            "admin",
            user_ids,
            10,
            "测试饰品",
            3,
            1,
            10,
            create_accessory,
            **kwargs,
        )


    def test_legacy_payload_and_progress_are_imported_on_resume(self) -> None:
        request = {
            "action": "destroy",
            "operator_id": "admin",
            "item_id": 10,
            "item_name": "测试饰品",
            "quality": 0,
            "quantity": 1,
            "max_accessories": 0,
        }
        payload = json.dumps(
            {"request": request, "users": ["b", "a"]},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "INSERT INTO admin_accessory_batch_operations"
                "(operation_id,action,payload,total,status) VALUES(?,?,?,?,?)",
                ("legacy", "destroy", payload, 2, "running"),
            )
            uow.execute(
                "INSERT INTO admin_accessory_batch_progress"
                "(operation_id,user_id,status,affected_quantity,result_json) "
                "VALUES('legacy','a','item_missing',0,'{}')"
            )

        result = self.repository.destroy(
            "legacy", "admin", ("a", "b"), 10, "测试饰品", 1
        )

        self.assertEqual((result.status, result.total, result.completed), ("applied", 2, 2))
        self.assertEqual((result.affected_users, result.skipped_users), (0, 2))
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            rows = uow.query_all(
                "SELECT user_id,status FROM admin_accessory_batch_targets "
                "WHERE operation_id='legacy' ORDER BY user_id"
            )
        self.assertEqual([(row["user_id"], row["status"]) for row in rows], [
            ("a", "item_missing"), ("b", "item_missing")
        ])

    def test_completed_legacy_batch_keeps_its_saved_summary(self) -> None:
        request = {
            "action": "destroy",
            "operator_id": "admin",
            "item_id": 10,
            "item_name": "测试饰品",
            "quality": 0,
            "quantity": 2,
            "max_accessories": 0,
        }
        payload = json.dumps(
            {"request": request, "users": ["a", "b"]},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "INSERT INTO admin_accessory_batch_operations"
                "(operation_id,action,payload,total,status) VALUES(?,?,?,?,?)",
                ("legacy-done", "destroy", payload, 2, "completed"),
            )
            uow.executemany(
                "INSERT INTO admin_accessory_batch_progress"
                "(operation_id,user_id,status,affected_quantity,result_json) "
                "VALUES('legacy-done',?,?,?,'{}')",
                (("a", "destroyed", 2), ("b", "item_missing", 0)),
            )

        result = self.repository.destroy(
            "legacy-done", "admin", ("a", "b"), 10, "测试饰品", 2
        )

        self.assertEqual((result.status, result.total, result.completed), ("duplicate", 2, 2))
        self.assertEqual((result.affected_quantity, result.affected_users, result.skipped_users), (2, 1, 1))
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            self.assertEqual(
                uow.query_one(
                    "SELECT COUNT(*) AS count FROM admin_accessory_batch_targets "
                    "WHERE operation_id='legacy-done'"
                )["count"],
                0,
            )

    def test_legacy_resume_low_disk_preserves_original_progress(self) -> None:
        request = {
            "action": "destroy",
            "operator_id": "admin",
            "item_id": 10,
            "item_name": "测试饰品",
            "quality": 0,
            "quantity": 1,
            "max_accessories": 0,
        }
        payload = json.dumps(
            {"request": request, "users": ["a", "b"]},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "INSERT INTO admin_accessory_batch_operations"
                "(operation_id,action,payload,total,status) VALUES(?,?,?,?,?)",
                ("legacy-low-space", "destroy", payload, 2, "running"),
            )
            uow.execute(
                "INSERT INTO admin_accessory_batch_progress"
                "(operation_id,user_id,status,affected_quantity,result_json) "
                "VALUES('legacy-low-space','a','item_missing',0,'{}')"
            )

        with patch(
            "nonebot_plugin_xiuxian_2.features.admin_asset.accessory_batch_repository.shutil.disk_usage",
            return_value=SimpleNamespace(free=0),
        ):
            result = self.repository.destroy(
                "legacy-low-space", "admin", ("a", "b"), 10, "测试饰品", 1
            )

        self.assertEqual((result.status, result.total, result.completed), (
            "insufficient_space", 2, 1
        ))
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            self.assertEqual(
                uow.query_one(
                    "SELECT COUNT(*) AS count FROM admin_accessory_batch_targets "
                    "WHERE operation_id='legacy-low-space'"
                )["count"],
                0,
            )
            self.assertEqual(
                uow.query_one(
                    "SELECT COUNT(*) AS count FROM admin_accessory_batch_progress "
                    "WHERE operation_id='legacy-low-space'"
                )["count"],
                1,
            )

    def test_low_disk_fails_before_persisting_a_batch(self) -> None:
        with patch(
            "nonebot_plugin_xiuxian_2.features.admin_asset.accessory_batch_repository.shutil.disk_usage",
            return_value=SimpleNamespace(free=0),
        ):
            result = self.grant("low-space", ("a", "b"), lambda uid: self.accessory(uid))

        self.assertEqual(result.status, "insufficient_space")
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            self.assertEqual(
                uow.query_one(
                    "SELECT COUNT(*) AS count FROM admin_accessory_batch_operations"
                )["count"],
                0,
            )


if __name__ == "__main__":
    unittest.main()
