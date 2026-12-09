from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import (
    ImpartClosingEnterService,
)
from tests.test_db_backend import db_backend


def test_impart_facade_defers_closing_enter_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_closing_enter_service_instance is None


def test_impart_closing_enter_handler_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_in_closing_"):source.index("async def impart_pk_out_closing_")]
    assert "impart_pk_application.closing_enter(" in handler
    assert "_run_impart_pk_action(" not in handler
    assert "_impart_closing_enter_service().enter(" not in handler
    assert "_impart_closing_enter_service_instance = None" in source
    assert "def _impart_closing_enter_service(" in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "impart_closing_enter_service.enter(" not in handler


class ImpartClosingEnterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("u", "天灵根"))
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("mortal", "伪灵根"))
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_cd VALUES(%s,0,'0',NULL)", ("u",))
            conn.execute("INSERT INTO user_cd VALUES(%s,0,'0',NULL)", ("mortal",))
        self.service = ImpartClosingEnterService(self.game, self.player)
        self.started_at = "2026-07-13 12:34:56.123456"

    def tearDown(self):
        self.tmp.cleanup()

    def state(self, user_id="u"):
        with db_backend.connection(self.game) as conn:
            cd = tuple(
                conn.execute(
                    "SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id=%s",
                    (user_id,),
                ).fetchone()
            )
        with db_backend.connection(self.player) as conn:
            if not conn.table_exists("statistics"):
                count = None
            else:
                row = conn.execute(
                    'SELECT "虚神界闭关次数" FROM statistics WHERE user_id=%s', (user_id,)
                ).fetchone()
                count = None if row is None else int(row[0])
        return cd, count


if __name__ == "__main__":
    unittest.main()
