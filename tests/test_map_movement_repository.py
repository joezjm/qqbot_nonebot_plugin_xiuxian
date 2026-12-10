from tests import mysql_client
import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapMovementSqlRepository


class MapMovementRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian(user_id,user_stamina) VALUES ('u', 20)")
            conn.execute("SELECT 1")
        with mysql_client.connect(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_status(user_id,realm,heaven,node_id,visited_nodes) VALUES ('u', '凡界', '一重天', 'n1', '[\"n1\"]')")

    def tearDown(self):
        self.tmp.cleanup()

    def test_move_and_replay(self):
        repo = MapMovementSqlRepository(self.game, self.player)
        kwargs: dict[str, object] = dict(operation_id="move-1", user_id="u", expected_position={"realm": "凡界", "heaven": "一重天", "node_id": "n1"}, target_position={"realm": "凡界", "heaven": "一重天", "node_id": "n2"}, expected_stamina=20, cost=5)
        first = repo.move(**kwargs)  # type: ignore[arg-type]
        second = repo.move(**kwargs)  # type: ignore[arg-type]
        self.assertEqual((first["status"], first["stamina"], second["status"]), ("applied", 15, "duplicate"))
        with mysql_client.connect(self.player) as conn:
            self.assertEqual(conn.execute("SELECT node_id,visited_nodes FROM map_status").fetchone(), ("n2", '["n1", "n2"]'))

    def test_stale_snapshot_does_not_write(self):
        repo = MapMovementSqlRepository(self.game, self.player)
        result = repo.move("move-2", "u", {"realm": "凡界", "heaven": "一重天", "node_id": "n2"}, {"realm": "凡界", "heaven": "一重天", "node_id": "n3"}, 20, 5)
        self.assertEqual(result["status"], "state_changed")


    def _projection(self, operation_id):
        with mysql_client.connect(self.game) as connection:
            stamina = connection.execute(
                "SELECT user_stamina FROM user_xiuxian WHERE user_id='u'"
            ).fetchone()
            receipt = connection.execute(
                "SELECT payload,stamina FROM map_movement_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchall()
        with mysql_client.connect(self.player) as connection:
            position = connection.execute(
                "SELECT realm,heaven,node_id,visited_nodes FROM map_status WHERE user_id='u'"
            ).fetchone()
        return stamina, position, receipt


if __name__ == "__main__":
    unittest.main()
