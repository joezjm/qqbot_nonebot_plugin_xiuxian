import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart.transaction_service import LoveSandUseService
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
    apply_impart_love_sand_operations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class LoveSandUseServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.impart, self.player = root / "game.db", root / "impart.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s)", ("u", 20016, 3, 3))
        with db_backend.transaction(self.impart) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO xiuxian_impart VALUES (%s,%s)", ("u", 7))
        with DatabaseUnitOfWork(self.game) as uow:
            apply_impart_love_sand_operations(uow)
            apply_impart_exact_crystal_game_receipts(uow)
        with DatabaseUnitOfWork(self.impart) as uow:
            apply_impart_exact_crystal_balances(uow)
        self.service = LoveSandUseService(self.game, self.impart, self.player)

    def tearDown(self): self.temp.cleanup()


if __name__ == "__main__": unittest.main()
