from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import NormalTrainingLifecycleService
from tests.test_db_backend import db_backend


ROOT = Path(__file__).resolve().parents[1]


def test_buff_training_handler_uses_feature_application_for_start_and_completion():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def up_exp_"):source.index("async def stone_exp_")]
    assert "buff_application.training_start(" in handler
    assert "buff_application.training_complete(" in handler
    assert "_normal_training_lifecycle_service" not in handler
    assert "_normal_training_lifecycle_service" not in source
    assert "if not start_result.ok" in handler
    assert 'start_result.status not in {"started", "duplicate"}' not in handler
    assert "if not result.ok" in handler
    assert "result.data" in handler


def test_normal_training_migrations_are_routed_to_game_and_player_owners():
    # The full plugin graph can be partially initialized by this module's
    # legacy command imports.  Inspect the startup catalog in a clean process.
    script = """
import json
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
catalog = build_migrations()
print(json.dumps({
    key: [item.version for item in migrations_for_database(catalog, key)]
    for key in ("game_db", "player_db")
}, ensure_ascii=False))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "XIUXIAN_AUTO_DOWNLOAD_RESOURCES": "false",
            "XIUXIAN_WEB_STATUS": "false",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout.splitlines()[-1])
    game = set(payload["game_db"])
    player = set(payload["player_db"])
    assert "buff.010" in game
    assert "buff.010" not in player
    assert "buff.011" in player
    assert "buff.011" not in game


class NormalTrainingLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.executemany("INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s,%s,%s)", [
                ("cultivator", 100, 50, 1, 2, 3, 4), ("mortal", 0, 20, 0, 0, 0, 0),
            ])
            conn.executemany("INSERT INTO user_cd VALUES(%s,0,0,NULL)", [("cultivator",), ("mortal",)])
        self.service = NormalTrainingLifecycleService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
