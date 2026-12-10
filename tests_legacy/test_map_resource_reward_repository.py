import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapResourceRewardSqlRepository
from tests.test_db_backend import db_backend


class MapResourceRewardRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian(user_id,user_stamina,stone) VALUES('u',10,5)")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            settlement = {"daily": {"date": "2026-09-14", "gather_count": 2, "resource_total_count": 5}}
            conn.execute("INSERT INTO map_interactive_actions VALUES('u','a','active','{}',?,?,?,?,?)", (json.dumps(settlement, ensure_ascii=True, sort_keys=True, separators=(",", ":")), "2026-09-14 00:00:00", "2026-09-14 00:01:00", 20, "2026-09-14 00:00:00"))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_daily_limit(user_id,date,gather_count,resource_total_count) VALUES('u','2026-09-14',2,5)")
            conn.execute("SELECT 1")
        self.repo = MapResourceRewardSqlRepository(self.game, self.player)
        self.settlement = {"daily": {"date": "2026-09-14", "gather_count": 2, "resource_total_count": 5}}

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, operation="r1", max_goods_num=99):
        return self.repo.settle(operation, "u", self.settlement["daily"], 10, 7, [{"id": 1, "name": "material", "type": "material", "amount": 2}], max_goods_num, action_id="a", action_settlement=self.settlement, cooldown_until="2026-09-14 00:02:00")

    def test_applies_assets_and_completes_action(self):
        self.assertEqual("applied", self.call()["status"])
        with db_backend.transaction(self.game) as conn:
            self.assertEqual((12, 2), tuple(conn.execute("SELECT stone,goods_num FROM user_xiuxian JOIN back USING(user_id)").fetchone()))
        with db_backend.transaction(self.player) as conn:
            self.assertEqual(("completed", "2026-09-14 00:02:00"), tuple(conn.execute("SELECT status,gather_cd_until FROM map_interactive_actions JOIN map_cooldown USING(user_id)").fetchone()))

    def test_replay_does_not_duplicate_assets(self):
        self.assertEqual("applied", self.call()["status"])
        self.assertEqual("duplicate", self.call()["status"])
        with db_backend.transaction(self.game) as conn:
            self.assertEqual(12, conn.execute("SELECT stone FROM user_xiuxian").fetchone()[0])

    def test_inventory_rejection_does_not_change_state(self):
        result = self.call(max_goods_num=1)
        self.assertEqual(("inventory_full", "inventory_full", "actor"), (result["status"], result["reason"], result["subject"]))
        with db_backend.transaction(self.game) as conn:
            self.assertEqual(5, conn.execute("SELECT stone FROM user_xiuxian").fetchone()[0])

    def test_operation_and_daily_rejections_keep_specific_reason(self):
        self.assertEqual("applied", self.call("conflict")["status"])
        conflict = self.call("conflict", max_goods_num=1)
        self.assertEqual(("state_changed", "operation_conflict"), (conflict["status"], conflict["reason"]))
        self.setUp()
        with db_backend.transaction(self.player) as conn:
            conn.execute("UPDATE map_daily_limit SET gather_count=9 WHERE user_id='u'")
        daily = self.call("daily")
        self.assertEqual(("state_changed", "daily_changed"), (daily["status"], daily["reason"]))


if __name__ == "__main__":
    unittest.main()
