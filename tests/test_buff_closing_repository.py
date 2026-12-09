import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, OutboxStore
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_closing_settlement_game
from nonebot_plugin_xiuxian_2.features.buff.closing_repository import ClosingSettlementSqlRepository
from tests.test_db_backend import db_backend


ROOT = (Path(__file__).resolve().parents[1] )


class ClosingSettlementRepositoryTests(unittest.TestCase):
    def test_missing_user_is_stable(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "game.db"
            with db_backend.transaction(db) as conn:
                conn.execute("SELECT 1")
                conn.execute("SELECT 1")
            with DatabaseUnitOfWork(db) as uow:
                OperationLedger().ensure_schema(uow)
                OutboxStore().ensure_schema(uow)
                apply_closing_settlement_game(uow)
            result = ClosingSettlementSqlRepository(db).settle("c1", "missing", "now", 1, 1, 1, 1, 1, 1)
            self.assertEqual(result.status, "user_missing")


    def test_migration_routing_assigns_projection_schema_to_owners(self):
        # Import the complete plugin graph in a clean interpreter.  Importing
        # it in this unittest process can collide with partially initialized
        # feature modules loaded by neighboring repository tests.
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
        self.assertIn("buff.008", game)
        self.assertNotIn("buff.008", player)
        self.assertIn("buff.009", player)
        self.assertNotIn("buff.009", game)
        self.assertIn("activity_state.003", game)
        self.assertNotIn("activity_state.003", player)

