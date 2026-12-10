import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapExploreStartSqlRepository
from tests.test_db_backend import db_backend


class MapExploreStartRepositoryTests(unittest.TestCase):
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
            conn.execute("INSERT INTO map_daily_limit(user_id,date,explore_count,resource_total_count) VALUES('u','2026-09-15',2,4)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_cooldown(user_id,explore_start_cd_until) VALUES('u','')")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_explore_status(user_id,running,node_type,node_name,start_time,duration_min,settlement,max_duration_min,interval_min) VALUES('u',0,'','','',0,'',0,0)")
        self.repo = MapExploreStartSqlRepository(self.game, self.player)
        self.position = {"realm": "凡界", "heaven": "一重天", "node_id": "n1"}
        self.status = {"running": 0, "node_type": "", "node_name": "", "start_time": "", "duration_min": 0, "settlement": "", "max_duration_min": 0, "interval_min": 0}
        self.daily = {"date": "2026-09-15", "explore_count": 2, "resource_total_count": 4}
        self.target = {"running": 1, "node_type": "遗迹", "node_name": "古迹", "start_time": "2026-09-15 12:00:00", "duration_min": 20, "settlement": "", "max_duration_min": 120, "interval_min": 20}

    def tearDown(self): self.tmp.cleanup()

    def call(self, operation="op", **changes):
        values = dict(expected_stamina=12, stamina_cost=6, expected_position=self.position, expected_status=self.status, expected_daily=self.daily, daily_limit=5, expected_cooldown="", cooldown_until="2026-09-15 12:00:30", new_status=self.target)
        values.update(changes)
        return self.repo.start(operation, "u", **values)

    def test_success_and_replay(self):
        self.assertEqual("applied", self.call()["status"])
        self.assertEqual("duplicate", self.call()["status"])
        with db_backend.connection(self.game) as conn: self.assertEqual(6, conn.execute("SELECT user_stamina FROM user_xiuxian").fetchone()[0])

    def test_stale_position_rejected(self):
        self.assertEqual("state_changed", self.call(expected_position=dict(self.position, node_id="n2"))["status"])


if __name__ == "__main__": unittest.main()
