from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import AwakenService
from nonebot_plugin_xiuxian_2.features.natal_treasure.application import NatalTreasureApplication
from nonebot_plugin_xiuxian_2.features.natal_treasure.migrations import (
    apply_natal_treasure_player_operations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from tests.test_db_backend import db_backend


class AwakenServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.player = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO natal_treasure (user_id, form) VALUES (%s, %s)", ("user", 0))
        self.service = AwakenService(self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def awaken(self, operation_id, seed=7):
        return self.service.awaken(operation_id, "user", 3, {1: (0.1, 0.2), 2: (0.3, 0.4)}, {1: ("一号",), 2: ("二号",)}, {2}, seed)

    def state(self):
        with db_backend.connection(self.player) as conn:
            return tuple(conn.execute("SELECT form, name, level, exp, max_exp, effect1_type, effect1_base_value, effect1_level, effect2_type, effect3_type, fate_revive_count, charge_status, soul_summon_count FROM natal_treasure WHERE user_id=%s", ("user",)).fetchone())


if __name__ == "__main__":
    unittest.main()
