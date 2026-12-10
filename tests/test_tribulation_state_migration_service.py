import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    TribulationStateMigrationService,
)
from tests.test_db_backend import db_backend


def test_breakthrough_facade_defers_state_migration_service_construction():
    breakthrough = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.breakthrough_tribulation"
    )
    assert breakthrough._tribulation_state_migration_service_instance is None


class TribulationStateMigrationServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
        self.service = TribulationStateMigrationService(self.database)

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
