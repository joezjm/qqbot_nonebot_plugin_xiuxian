import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapExploreStatusSqlWriteRepository
from tests.test_db_backend import db_backend


class MapExploreStatusWriteRepositoryTests(unittest.TestCase):
    def test_save_modern_status(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "player.db"
            with db_backend.transaction(database) as conn:
                conn.execute(
                    "SELECT 1"


                )
            repository = MapExploreStatusSqlWriteRepository(database)
            state = {
                "running": 1,
                "node_type": "遗迹",
                "node_name": "古迹",
                "start_time": "2026-09-22 10:00:00",
                "duration_min": 20,
                "settlement": '{"stone": 3}',
                "max_duration_min": 120,
                "interval_min": 20,
            }
            self.assertEqual(repository.save("u", state), state)


if __name__ == "__main__":
    unittest.main()
