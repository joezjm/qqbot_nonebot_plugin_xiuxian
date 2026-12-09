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


    def test_changed_replay_conflicts_without_overwrite(self):
        self.service.migrate("migration:u", "u", {"current_rate": 45})

        result = self.service.migrate(
            "migration:u", "u", {"current_rate": 80}
        )

        self.assertEqual("operation_conflict", result.status)
        self.assertEqual(45, result.state["current_rate"])
        with db_backend.connection(self.database) as conn:
            rate = conn.execute(
                "SELECT current_rate FROM user_tribulation WHERE user_id='u'"
            ).fetchone()[0]
            self.assertEqual(45, rate)


if __name__ == "__main__":
    unittest.main()
