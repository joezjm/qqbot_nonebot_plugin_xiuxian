from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication
from tests.test_db_backend import db_backend


class DungeonTeamQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO teams VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    "team-2",
                    "public-team-id",
                    "trial",
                    '{"invalid": true}',
                    '[1001, "1002", null, {"bad": true}]',
                    "2026-09-28 12:00:00",
                    "invalid",
                    "invalid",
                ),
            )
        self.application = DungeonTeamApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
