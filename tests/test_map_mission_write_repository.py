import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.map.repository import MapMissionSqlWriteRepository
from tests.test_db_backend import db_backend


class MapMissionWriteRepositoryTests(unittest.TestCase):
    def test_save_upserts_complete_mission_state(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "player.db"
            with db_backend.transaction(database) as conn:
                conn.execute(
                    "SELECT 1"


                )
            repository = MapMissionSqlWriteRepository(database)
            state = {
                "date": "2026-09-22",
                "mission_type": "gather",
                "target": 5,
                "claimed": 0,
                "settlement": '{"stone": 10}',
            }
            self.assertEqual(repository.save("u", state), state)
            self.assertEqual(repository.save("u", {**state, "claimed": 1})["claimed"], 1)


if __name__ == "__main__":
    unittest.main()
