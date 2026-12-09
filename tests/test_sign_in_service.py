from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.features.sign_in.repository import SignInRepository


class _Random:
    @staticmethod
    def randint(lower: int, upper: int) -> int:
        return 25


class SignInApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id, is_sign, stone) VALUES (?, ?, ?)", ("u1", 0, 100))
            uow.execute("INSERT INTO user_xiuxian(user_id, is_sign, stone) VALUES (?, ?, ?)", ("u2", 1, 200))
            OperationLedger().ensure_schema(uow)
            SignInRepository().ensure_schema(uow)
        self.application = SignInApplication(self.database, random_source=_Random())

    def tearDown(self) -> None:
        self.directory.cleanup()


if __name__ == "__main__":
    unittest.main()
