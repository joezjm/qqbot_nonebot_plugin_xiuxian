from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.back.accessory_upgrade_application import (
    AccessoryUpgradeApplication,
)
from nonebot_plugin_xiuxian_2.features.back.migrations import apply_accessory_affix_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.attached_uow import AttachedDatabaseUnitOfWork


class FixedRandom:
    def sample(self, values, count):
        return list(values)[:count]

    def uniform(self, low, high):
        return low


class AccessoryUpgradeApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        self.main = {
            "uid": "main",
            "item_id": 101,
            "name": "烈阳戒指",
            "part": "戒指",
            "set_type": "烈阳",
            "quality": 3,
            "wash_count": 8,
            "affixes": [
                {"type": "攻击", "value": 0.12},
                {"type": "速度", "value": 20},
            ],
            "locked_affixes": [0],
        }
        self.material_one = dict(self.main, uid="material-1", wash_count=0)
        self.material_two = dict(self.main, uid="material-2", wash_count=2)
        self.other = dict(self.main, uid="other", item_id=999)
        equipped = {"戒指": self.main}
        bag = [self.material_one, self.material_two, self.other]
        with mysql_client.connect(self.player) as conn:
            conn.execute(
                "INSERT INTO player_accessory(user_id,equipped,bag) VALUES(?,?,?)",
                ("u", json.dumps(equipped, ensure_ascii=False), json.dumps(bag, ensure_ascii=False)),
            )
        with DatabaseUnitOfWork(self.game) as uow:
            apply_accessory_affix_operations(uow)
        self.application = AccessoryUpgradeApplication(
            self.game, self.player, random_source=FixedRandom()
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self):
        with mysql_client.connect(self.player) as conn:
            row = conn.execute(
                "SELECT equipped,bag FROM player_accessory WHERE user_id='u'"
            ).fetchone()
        return json.loads(row[0]), json.loads(row[1])

    def test_upgrade_replay_fills_affix_and_consumes_materials(self) -> None:
        equipped, bag = self.state()
        first = self.application.upgrade(
            "upgrade-1",
            "u",
            "戒指",
            equipped,
            bag,
            ("material-1", "material-2"),
        )
        duplicate = self.application.upgrade(
            "upgrade-1",
            "u",
            "戒指",
            equipped,
            bag,
            ("material-1", "material-2"),
        )
        self.assertEqual((first.status, duplicate.status), ("applied", "duplicate"))
        self.assertEqual(first.affected, 2)
        self.assertEqual(first.accessory["quality"], 4)
        self.assertEqual(first.accessory["wash_count"], 0)
        self.assertEqual(len(first.accessory["affixes"]), 3)
        self.assertEqual(first.accessory["locked_affixes"], [0])
        self.assertEqual([item["uid"] for item in self.state()[1]], ["other"])

    def test_stale_snapshot_and_material_mismatch_do_not_mutate(self) -> None:
        equipped, bag = self.state()
        stale = dict(equipped, 戒指=dict(self.main, wash_count=99))
        self.assertEqual(
            self.application.upgrade(
                "stale", "u", "戒指", stale, bag, ("material-1", "material-2")
            ).status,
            "state_changed",
        )
        mismatch = dict(self.material_one, item_id=999)
        mismatched_bag = [mismatch, self.material_two, self.other]
        self.assertEqual(
            self.application.upgrade(
                "mismatch",
                "u",
                "戒指",
                equipped,
                mismatched_bag,
                ("material-1", "material-2"),
            ).status,
            "material_mismatch",
        )
        self.assertEqual(self.state(), (equipped, bag))


    def snapshot(self):
        with mysql_client.connect(self.player) as conn:
            state = conn.execute("SELECT * FROM player_accessory ORDER BY user_id").fetchall()
        with mysql_client.connect(self.game) as conn:
            receipts = conn.execute(
                "SELECT operation_id,action,payload,result_json "
                "FROM accessory_transaction_operations ORDER BY operation_id"
            ).fetchall()
        return state, receipts

    def assert_rejected_write(self, database, event, fault, reason):
        before = self.snapshot()
        equipped, bag = self.state()
        with mysql_client.connect(database) as conn:
            conn.execute("CREATE TABLE isolated_upgrade_effect(effect INTEGER)")
            conn.execute(
                f"CREATE TRIGGER reject_upgrade {event} BEGIN "
                f"INSERT INTO isolated_upgrade_effect VALUES(1); {fault}; END"
            )
        result = self.application.upgrade(
            "rejected-upgrade", "u", "戒指", equipped, bag, ("material-1", "material-2"),
        )
        self.assertEqual((result.status, result.reason), ("failed", reason))
        self.assertEqual(result.subject, "main")
        self.assertEqual(self.snapshot(), before)
        with mysql_client.connect(database) as conn:
            self.assertEqual(conn.execute("SELECT * FROM isolated_upgrade_effect").fetchall(), [])
            conn.execute("DROP TRIGGER reject_upgrade")
        recovered = self.application.upgrade(
            "rejected-upgrade", "u", "戒指", equipped, bag, ("material-1", "material-2"),
        )
        self.assertEqual(recovered.status, "applied")
        self.assertEqual(self.state()[0]["戒指"]["quality"], 4)
        self.assertEqual(self.state()[0]["戒指"]["wash_count"], 0)
        self.assertEqual(self.state()[1], [self.other])
        after = self.snapshot()
        replay = self.application.replay("rejected-upgrade")
        self.assertEqual((replay.status, replay.accessory), ("duplicate", recovered.accessory))
        self.assertEqual(self.snapshot(), after)
        for database in (self.game, self.player):
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                self.assertEqual(uow.query_one("PRAGMA integrity_check"), {"integrity_check": "ok"})


if __name__ == "__main__":
    unittest.main()
