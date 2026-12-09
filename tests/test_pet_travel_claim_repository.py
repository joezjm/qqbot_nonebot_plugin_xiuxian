import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, OutboxStore, ReconcileService
from nonebot_plugin_xiuxian_2.features.pet.application import PetApplication
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_travel_claim
from nonebot_plugin_xiuxian_2.features.pet.repository import PetTravelClaimSqlRepository


class RecordingEffects:
    def __init__(self) -> None:
        self.event_ids: list[str] = []

    def dispatch(self, event_id: str) -> bool:
        self.event_ids.append(event_id)
        return True


class PetTravelClaimSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        self.travel = {"pet_uid": "p", "start_at": 1, "end_at": 2, "duration_hours": 8}
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u',100,200)")
            uow.execute("SELECT 1")
            apply_pet_travel_claim(uow)
            OperationLedger().ensure_schema(uow)
            OutboxStore().ensure_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet_item VALUES('u','p',0)")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO player_pet VALUES('u',?)", (json.dumps(self.travel, ensure_ascii=False),))

    def tearDown(self) -> None:
        self.temp.cleanup()


