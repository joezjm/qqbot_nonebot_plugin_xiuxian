from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import json

from nonebot_plugin_xiuxian_2.features.tianti_training.repository import StoneTrainingSqlRepository, TiantiProfileReader


class StoneTrainingSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        (root / "炼体").mkdir()
        (root / "炼体" / "炼体境界.json").write_text(
            json.dumps({"初境": {"rank": 1, "need_hp": 0}}, ensure_ascii=False), encoding="utf-8"
        )
        from tests import mysql_client
        with mysql_client.connect(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES ('user', 1000)")
            conn.execute("SELECT 1")
        with mysql_client.connect(self.player) as conn:
            conn.execute("SELECT 1")

        self.repository = StoneTrainingSqlRepository(
            self.game, self.player,
            cap_provider=lambda _data: 1000,
            profile_reader=TiantiProfileReader(root),
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def call(self, operation_id="op-1", requested_stone=100, cap=1000):
        self.repository._cap_provider = lambda _data: cap
        return self.repository.train(operation_id, "user", requested_stone)

    def read(self, database: Path, sql: str):
        from tests import mysql_client
        with mysql_client.connect(database) as conn:
            row = conn.execute(sql).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
