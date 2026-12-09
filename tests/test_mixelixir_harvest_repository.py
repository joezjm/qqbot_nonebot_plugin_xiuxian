import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.harvest_repository import MixelixirHarvestSqlRepository
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_operations
from tests.test_db_backend import db_backend


class MixelixirHarvestRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO mix_elixir_info VALUES('u','2026-01-01 00:00:00')")
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_mixelixir_operations(uow)

    def tearDown(self):
        self.temp.cleanup()


