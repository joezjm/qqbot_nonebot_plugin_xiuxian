import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.impart.transaction_service import CardDisassembleService
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_card_operations,
    apply_impart_exact_crystal_balances,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class CardDisassembleServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "impart.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "卡", 4))
            conn.execute("INSERT INTO xiuxian_impart VALUES (%s,%s)", ("u", 10))
        with DatabaseUnitOfWork(self.db) as uow:
            apply_impart_card_operations(uow)
            apply_impart_exact_crystal_balances(uow)
        self.service = CardDisassembleService(self.db)

    def tearDown(self):
        self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.db) as conn:
            card = conn.execute("SELECT quantity FROM impart_cards WHERE user_id=%s AND card_name=%s", ("u", "卡")).fetchone()[0]
            stone_row = conn.execute(
                "SELECT stone_num,stone_num_exact FROM xiuxian_impart WHERE user_id=%s",
                ("u",),
            ).fetchone()
            stone = stone_row[1] if stone_row[1] is not None else stone_row[0]
            return int(card), int(stone)


if __name__ == "__main__":
    unittest.main()
