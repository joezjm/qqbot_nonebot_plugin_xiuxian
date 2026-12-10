import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OutboxStore
from nonebot_plugin_xiuxian_2.features.map.repository import MapMissionClaimSqlRepository


class Clock:
    def now(self):
        return datetime(2026, 9, 15, 12)


class MissionRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',10)")
            uow.execute(
                "SELECT 1"


            )
            uow.execute(
                "SELECT 1"

            )
            OutboxStore().ensure_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute("INSERT INTO map_mission(user_id,date,mission_type,target,claimed,settlement) VALUES('u','2026-09-15','gather',5,0,'snap')")
            uow.execute(
                "SELECT 1"
            )
            uow.execute("INSERT INTO map_daily_limit(user_id,date,gather_count) VALUES('u','2026-09-15',5)")
        self.repository = MapMissionClaimSqlRepository(self.game, self.player, clock=Clock())
        self.mission = {
            "date": "2026-09-15",
            "mission_type": "gather",
            "target": 5,
            "claimed": 0,
            "settlement": "snap",
        }
        self.daily = {"date": "2026-09-15", "gather_count": 5}

    def tearDown(self):
        self.temp.cleanup()

    def claim(self, operation_id="x", daily=None):
        return self.repository.claim(
            operation_id,
            "u",
            self.mission,
            daily or self.daily,
            "gather_count",
            7,
            [{"id": 1, "name": "m", "type": "m", "amount": 2}],
            99,
        )

    def test_success_replay(self):
        first = self.claim()
        replay = self.claim()
        self.assertEqual(("applied", "duplicate"), (first["status"], replay["status"]))
        self.assertEqual(first["effects_event_id"], replay["effects_event_id"])
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            event = uow.query_one(
                "SELECT event_type,payload_json FROM domain_outbox WHERE event_id=?",
                (first["effects_event_id"],),
            )
            self.assertEqual("game_event.projection", event["event_type"])
            self.assertEqual("map_mission_complete", json.loads(event["payload_json"])["event_key"])
            self.assertEqual(1, uow.query_one("SELECT COUNT(*) AS n FROM domain_outbox")["n"])

    def test_legacy_receipt_without_outbox_does_not_offer_dispatch(self):
        first = self.claim("legacy")
        with DatabaseUnitOfWork(self.game) as uow:
            pass
        replay = self.claim("legacy")
        self.assertEqual("duplicate", replay["status"])
        self.assertNotIn("effects_event_id", replay)


    def test_incomplete(self):
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("UPDATE map_daily_limit SET gather_count=4")
        result = self.claim("incomplete", {"date": "2026-09-15", "gather_count": 4})
        self.assertEqual(("not_completed", "not_completed", "actor"), (result["status"], result["reason"], result["subject"]))

    def test_stale(self):
        result = self.repository.claim(
            "stale", "u", {**self.mission, "settlement": "bad"}, self.daily,
            "gather_count", 0, [], 99,
        )
        self.assertEqual(("state_changed", "mission_changed"), (result["status"], result["reason"]))


if __name__ == "__main__":
    unittest.main()
