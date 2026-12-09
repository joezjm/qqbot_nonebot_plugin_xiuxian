import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonSessionSqlRepository
from tests.test_db_backend import db_backend


class DungeonExploreSettlementBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',80,30,100,1000)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_cd VALUES('u',0)")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_dungeon_status VALUES('u','d','D','not_started',0,3,'2026-07-15',1,'reset-1')")
            conn.execute("SELECT 1")
        self.repo = DungeonSessionSqlRepository(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, **changes):
        plan = {
            "expected_status": {"dungeon_id":"d","dungeon_name":"D","dungeon_status":"not_started","current_layer":0,"total_layers":3,"last_reset_date":"2026-07-15","reset_generation":1,"reset_operation_id":"reset-1"},
            "team": None,
            "members": [{"user_id":"u","expected":{"hp":80,"mp":30,"stone":100,"exp":1000,"cd_type":0},"final_hp":55,"final_mp":12,"stone_delta":7,"exp_delta":9,"items":[{"id":9,"name":"奖品","type":"道具","amount":1,"expected_num":0,"expected_bind_num":0}]}],
            "advance": True,
            "complete": False,
            "response": {"message":"done"},
        }
        plan.update(changes)
        return plan

    def state(self):
        with db_backend.connection(self.game) as conn:
            wallet = tuple(conn.execute("SELECT hp,mp,stone,exp FROM user_xiuxian WHERE user_id='u'").fetchone())
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=9").fetchone()
        with db_backend.connection(self.player) as conn:
            dungeon = tuple(conn.execute("SELECT dungeon_status,current_layer FROM player_dungeon_status WHERE user_id='u'").fetchone())
        return wallet, tuple(item) if item else None, dungeon


if __name__ == "__main__":
    unittest.main()
