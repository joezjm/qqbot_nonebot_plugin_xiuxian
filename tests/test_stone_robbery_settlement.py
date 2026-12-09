from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    StoneRobberySettlementService,
)
from tests.test_db_backend import db_backend


def test_base_facade_does_not_construct_robbery_compatibility_service():
    base = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.base_commands"
    )
    assert not hasattr(base, "_stone_robbery_service_instance")


def test_stone_robbery_handler_uses_base_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("@rob_stone.handle"):source.index("@view_logs.handle")]
    assert "base_application.get_stone_robbery_result(" in handler
    assert "base_application.settle_stone_robbery(" in handler
    assert "StoneRobberySettlementService" not in source
    assert "_stone_robbery_service(" not in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "stone_robbery_service.settle(" not in source


class StoneRobberySettlementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_db = root / "game.sqlite3"
        self.player_db = root / "player.sqlite3"
        with db_backend.transaction(self.game_db) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s,%s)",
                (
                    ("robber", 100, 80, 20, 500, 200),
                    ("victim", 120, 90, 30, 600, 1000),
                    ("third", 140, 100, 40, 700, 300),
                ),
            )
        self.service = StoneRobberySettlementService(self.game_db, self.player_db)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def expected(hp, mp, stamina, exp, stone):
        return {
            "hp": hp,
            "mp": mp,
            "user_stamina": stamina,
            "exp": exp,
            "stone": stone,
        }

    def settle(self, operation_id="robbery-op", **changes):
        request = {
            "expected_robber": self.expected(100, 80, 20, 500, 200),
            "expected_victim": self.expected(120, 90, 30, 600, 1000),
            "robber_final": (70, 80),
            "victim_final": (1, 90),
            "winner_id": "robber",
            "battle_messages": ["robber attacks", "robber wins"],
            "stamina_cost": 15,
        }
        request.update(changes)
        return self.service.settle(
            operation_id, "robber", "victim", **request
        )

    def states(self):
        with db_backend.connection(self.game_db) as conn:
            return [
                tuple(row)
                for row in conn.execute(
                    "SELECT user_id,hp,mp,user_stamina,exp,stone FROM user_xiuxian "
                    "WHERE user_id IN ('robber','victim') ORDER BY user_id"
                ).fetchall()
            ]

    def stat(self, user_id, key):
        with db_backend.connection(self.player_db) as conn:
            row = conn.execute(
                f'SELECT {db_backend.quote_ident(key)} FROM statistics WHERE user_id=%s',
                (user_id,),
            ).fetchone()
            return int(row[0] or 0) if row else 0


if __name__ == "__main__":
    unittest.main()
