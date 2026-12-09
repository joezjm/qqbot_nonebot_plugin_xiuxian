import json
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_dongfu_status_schema
from nonebot_plugin_xiuxian_2.features.dongfu.harvest_repository import DongfuHarvestSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.plant_slots import canonical_plant_slots, empty_plant_slot
from tests.dongfu_fixtures import install_operation_schema
from tests.test_db_backend import db_backend

class DongfuHarvestRepositoryTests(unittest.TestCase):
    pass


class DongfuHarvestSnapshotRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u')")
        self.slots = [empty_plant_slot(index) for index in range(1, 4)]
        self.slots[0].update(
            {
                "seed_id": 21001,
                "seed_name": "青灵草种",
                "plant_start": "2026-01-01 00:00:00",
                "plant_finish": "2026-01-01 01:00:00",
            }
        )
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO dongfu_status VALUES('u',1,3)")
            apply_map_dongfu_status_schema(uow)
            uow.execute(
                "UPDATE dongfu_status SET plant_slots=?,planting=1,plant_seed_id=21001,"
                "plant_start='2026-01-01 00:00:00',plant_finish='2026-01-01 01:00:00' "
                "WHERE user_id='u'",
                (canonical_plant_slots(self.slots),),
            )
        install_operation_schema(self.game)
        self.repository = DongfuHarvestSqlRepository(self.game, self.player)
        self.snapshot = {
            "expected_slots": self.slots,
            "failed_slots": [],
            "items": [{"id": 1, "name": "材料", "type": "材料", "amount": 2}],
            "slot_numbers": [1],
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def prepare(self, snapshot=None, expected_slots=None, operation_id="event"):
        return self.repository.prepare_snapshot(
            operation_id,
            "u",
            self.slots if expected_slots is None else expected_slots,
            self.snapshot if snapshot is None else snapshot,
            base_plot_count=3,
            max_plot_count=6,
            fertilizer_max=3,
            seed_names={21001: "青灵草种"},
        )

    def read_status(self):
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            return uow.query_one(
                "SELECT plant_slots,planting,plant_seed_id,harvest_settlement "
                "FROM dongfu_status WHERE user_id='u'"
            )


