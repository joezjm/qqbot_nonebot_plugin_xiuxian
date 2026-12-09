from __future__ import annotations

import tempfile
import threading
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import ImpartProjectJoinService
from tests.test_db_backend import db_backend


def test_impart_facade_defers_project_join_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_project_join_service_instance is None


def test_impart_project_binding_and_handler_are_lazy():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    world_source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/xu_world.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_project_"):source.index("async def impart_top_")]
    assert "xu_world.bind_service(_impart_project_join_service)" in source
    assert "impart_pk_application.project_join(" in handler
    assert "_impart_project_join_service().join(" not in handler
    assert "def _bound_service(self):" in world_source
    assert "if callable(self.service):" in world_source


class ImpartProjectJoinTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.player = Path(self.tmp.name) / "player.db"
        self.service = ImpartProjectJoinService(self.player, capacity=2)

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        with db_backend.connection(self.player) as conn:
            members = tuple(row[0] for row in conn.execute(
                "SELECT user_id FROM impart_project_members ORDER BY user_id"
            ).fetchall())
            states = tuple(tuple(row) for row in conn.execute(
                "SELECT user_id,pk_num FROM impart_pk_state ORDER BY user_id"
            ).fetchall())
            stats = tuple(tuple(row) for row in conn.execute(
                'SELECT user_id,"虚神界投影次数" FROM statistics ORDER BY user_id'
            ).fetchall())
        return members, states, stats


if __name__ == "__main__":
    unittest.main()
