from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminPlayerStatusResetService,
)
from tests.test_db_backend import db_backend


def test_admin_facade_defers_player_status_service_construction():
    admin = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.admin.presentation.admin_commands"
    )
    assert admin._admin_player_status_reset_service_instance is None
    assert admin._admin_player_status_batch_reset_service_instance is None


class AdminPlayerStatusResetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',101,1,2,3,4)")
        self.service = AdminPlayerStatusResetService(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT exp,hp,mp,atk,user_stamina FROM user_xiuxian "
                    "WHERE user_id='u'"
                ).fetchone()
            )

    def reset(self, operation="reset", **changes):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_id="u",
            expected_state=(101, 1, 2, 3, 4),
            max_stamina=20,
            target_name="道友",
        )
        values.update(changes)
        return self.service.reset(**values)


if __name__ == "__main__":
    unittest.main()
