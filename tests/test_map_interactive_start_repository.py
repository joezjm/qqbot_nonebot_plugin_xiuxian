import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapInteractiveStartSqlRepository
from tests.test_db_backend import db_backend


class MapInteractiveStartRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian(user_id,user_stamina) VALUES('u',12)")
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_status(user_id,realm,heaven,node_id) VALUES('u','凡界','一重天','n1')")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_daily_limit(user_id,date,gather_count,resource_total_count) VALUES('u','2026-09-15',2,4)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_cooldown(user_id,gather_cd_until) VALUES('u','')")
            conn.execute("SELECT 1")
        self.repo = MapInteractiveStartSqlRepository(self.game, self.player)
        self.position = {"realm": "凡界", "heaven": "一重天", "node_id": "n1"}
        self.daily = {"date": "2026-09-15", "gather_count": 2, "resource_total_count": 4}

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, operation="op", *, start_ts="2026-09-15 12:00:00", expected_cooldown="", **changes):
        values = dict(
            expected_stamina=12,
            stamina_cost=6,
            expected_position=self.position,
            expected_daily=self.daily,
            daily_limit=5,
            expected_cooldown=expected_cooldown,
            action={
                "action_id": operation,
                "action": "采集",
                "start_ts": start_ts,
                "ready_ts": "2026-09-15 12:00:10",
                "expire_ts": "2026-09-15 12:01:00",
                "cooldown_sec": 20,
            },
        )
        values.update(changes)
        return self.repo.start(operation, "u", "采集", **values)


    def test_active_cooldown_is_enforced_and_replayed(self):
        with db_backend.transaction(self.player) as conn:
            conn.execute("UPDATE map_cooldown SET gather_cd_until='2026-09-15 12:00:30' WHERE user_id='u'")
        result = self.call(expected_cooldown="2026-09-15 12:00:30")
        self.assertEqual("cooldown", result["status"])
        self.assertEqual("2026-09-15 12:00:30", result["action"]["cooldown_until"])
        replay = self.call(expected_cooldown="2026-09-15 12:00:30")
        self.assertEqual("cooldown", replay["status"])
        self.assertEqual("2026-09-15 12:00:30", replay["action"]["cooldown_until"])
        with db_backend.connection(self.game) as conn:
            self.assertEqual(12, conn.execute("SELECT user_stamina FROM user_xiuxian").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
