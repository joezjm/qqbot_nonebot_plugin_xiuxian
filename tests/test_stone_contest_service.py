from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import StoneContestService
from tests.test_db_backend import db_backend


def test_base_facade_does_not_construct_theft_compatibility_service():
    base = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.base_commands"
    )
    assert not hasattr(base, "_stone_contest_service_instance")


def test_stone_theft_handler_uses_base_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("@steal_stone.handle"):source.index("@rob_stone.handle")]
    assert "base_application.get_stone_theft_result(" in handler
    assert "base_application.settle_stone_theft(" in handler
    assert "StoneContestService" not in source
    assert "_stone_contest_service(" not in source


class StoneContestServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("payer", 100, 20))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("receiver", 20, 20))
        self.service = StoneContestService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def balances(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                int(row[0])
                for row in conn.execute(
                    "SELECT stone FROM user_xiuxian "
                    "WHERE user_id IN ('payer','receiver') ORDER BY user_id"
                ).fetchall()
            )

    def stamina(self, user_id):
        with db_backend.connection(self.database) as conn:
            return int(
                conn.execute(
                    "SELECT user_stamina FROM user_xiuxian WHERE user_id=%s", (user_id,)
                ).fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
