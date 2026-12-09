import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_normal_training_game
from nonebot_plugin_xiuxian_2.features.buff.training_complete_repository import NormalTrainingCompleteSqlRepository
from tests.test_db_backend import db_backend


class NormalTrainingCompleteRepositoryTests(unittest.TestCase):
    def test_missing_operation_is_stable(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "game.db"
            player = Path(temp) / "player.db"
            with db_backend.transaction(game) as conn:
                conn.execute("SELECT 1")
                conn.execute("SELECT 1")
            with DatabaseUnitOfWork(game) as uow:
                apply_normal_training_game(uow)
            result = NormalTrainingCompleteSqlRepository(game, player).complete("missing", "2026-W01")
            self.assertEqual(result.status, "operation_missing")
