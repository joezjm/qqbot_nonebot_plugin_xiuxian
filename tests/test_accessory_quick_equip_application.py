from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.back.accessory_quick_equip_application import (
    AccessoryQuickEquipApplication,
)
from nonebot_plugin_xiuxian_2.features.back.migrations import apply_accessory_affix_operations
from nonebot_plugin_xiuxian_2.features.accessory_package.attached_migrations import (
    apply_attached_player_accessory,
    apply_attached_player_accessory_operations,
    apply_attached_player_accessory_presets,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.attached_uow import AttachedDatabaseUnitOfWork


class AccessoryQuickEquipApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        self.old = {"uid": "old", "name": "旧手镯", "part": "手镯"}
        self.target = {"uid": "target", "name": "新手镯", "part": "手镯"}
        self.ring = {"uid": "ring", "name": "戒指", "part": "戒指"}
        self.equipped = {"手镯": self.old, "戒指": self.ring, "手环": None, "项链": None}
        self.bag = [self.target]
        self.preset = {
            "手镯": "target",
            "戒指": "ring",
            "手环": None,
            "项链": "missing",
        }
        with mysql_client.connect(self.player) as conn:
            conn.execute(
                "INSERT INTO player_accessory(user_id,equipped,bag,preset_1,preset_2,preset_3) VALUES(?,?,?,?,?,?)",
                (
                    "u",
                    json.dumps(self.equipped, ensure_ascii=False),
                    json.dumps(self.bag, ensure_ascii=False),
                    json.dumps(self.preset, ensure_ascii=False),
                    json.dumps(self.preset, ensure_ascii=False),
                    json.dumps(self.preset, ensure_ascii=False),
                ),
            )
        with DatabaseUnitOfWork(self.game) as uow:
            apply_accessory_affix_operations(uow)
        with AttachedDatabaseUnitOfWork(
            self.game, attachments={"player_data": self.player}, immediate=True
        ) as uow:
            apply_attached_player_accessory(uow)
            apply_attached_player_accessory_operations(uow)
            apply_attached_player_accessory_presets(uow)
        self.application = AccessoryQuickEquipApplication(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self):
        with mysql_client.connect(self.player) as conn:
            row = conn.execute(
                "SELECT equipped,bag,preset_1 FROM player_accessory WHERE user_id='u'"
            ).fetchone()
        return json.loads(row[0]), json.loads(row[1]), json.loads(row[2])

    def test_equip_replay_swaps_and_cleans_missing_uid(self) -> None:
        first = self.application.equip(
            "equip-1", "u", 1, self.equipped, self.bag, self.preset
        )
        duplicate = self.application.equip(
            "equip-1", "u", 1, self.equipped, self.bag, self.preset
        )
        self.assertEqual((first.status, duplicate.status), ("applied", "duplicate"))
        self.assertEqual((first.affected, duplicate.affected), (1, 1))
        self.assertEqual(first.details, duplicate.details)
        equipped, bag, preset = self.state()
        self.assertEqual(equipped["手镯"]["uid"], "target")
        self.assertEqual([item["uid"] for item in bag], ["old"])
        self.assertIsNone(preset["项链"])
        self.assertEqual(first.details["skipped"], [{"slot": "戒指", "reason": "already_equipped"}])

    def test_part_mismatch_preserves_state(self) -> None:
        wrong = {"uid": "wrong", "name": "错位戒指", "part": "戒指"}
        equipped = {"手镯": None, "戒指": None, "手环": None, "项链": None}
        bag = [wrong]
        preset = {"手镯": "wrong", "戒指": None, "手环": None, "项链": None}
        with mysql_client.connect(self.player) as conn:
            conn.execute(
                "UPDATE player_accessory SET equipped=?,bag=?,preset_1=? WHERE user_id='u'",
                (json.dumps(equipped), json.dumps(bag), json.dumps(preset)),
            )
        result = self.application.equip("mismatch", "u", 1, equipped, bag, preset)
        self.assertEqual(result.status, "applied")
        self.assertEqual(result.affected, 0)
        self.assertEqual(result.details["skipped"][0]["reason"], "part_mismatch")
        self.assertEqual(self.state(), (equipped, bag, preset))


    def snapshot(self):
        with mysql_client.connect(self.player) as conn:
            state = conn.execute("SELECT * FROM player_accessory").fetchall()
        with mysql_client.connect(self.game) as conn:
            receipts = conn.execute("SELECT * FROM accessory_transaction_operations").fetchall()
        return state, receipts

    def assert_rejected_write(self, database, event, fault, reason):
        before = self.snapshot()
        with mysql_client.connect(database) as conn:
            conn.execute("CREATE TABLE isolated_quick_equip_effect(effect INTEGER)")
            conn.execute(
                f"CREATE TRIGGER reject_quick_equip {event} BEGIN "
                f"INSERT INTO isolated_quick_equip_effect VALUES(1); {fault}; END"
            )
        result = self.application.equip("rejected-switch", "u", 1, self.equipped, self.bag, self.preset)
        self.assertEqual((result.status, result.reason), ("failed", reason))
        self.assertEqual(result.subject, "preset:1")
        self.assertEqual(self.snapshot(), before)
        with mysql_client.connect(database) as conn:
            self.assertEqual(conn.execute("SELECT * FROM isolated_quick_equip_effect").fetchall(), [])
            conn.execute("DROP TRIGGER reject_quick_equip")
        recovered = self.application.equip("rejected-switch", "u", 1, self.equipped, self.bag, self.preset)
        self.assertEqual(recovered.status, "applied")
        self.assertEqual(self.state()[0]["手镯"], self.target)
        self.assertEqual(self.state()[1], [self.old])
        self.assertIsNone(self.state()[2]["项链"])
        after = self.snapshot()
        replay = self.application.replay("rejected-switch")
        self.assertEqual((replay.status, replay.details), ("duplicate", recovered.details))
        self.assertEqual(self.snapshot(), after)
        for database in (self.game, self.player):
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                self.assertEqual(uow.query_one("PRAGMA integrity_check"), {"integrity_check": "ok"})


if __name__ == "__main__":
    unittest.main()
