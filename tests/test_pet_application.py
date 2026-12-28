from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.pet.application import PetApplication
from nonebot_plugin_xiuxian_2.features.pet.migrations import (
    apply_pet_game_operations,
    apply_pet_player_operations,
    apply_pet_travel_claim,
)


class _Repository:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def travel_claim(self, *args, **kwargs):
        self.calls.append("claim")
        return {"status": "applied", "stone": 10, "exp": 20, "items": [(1, 2)]}

    def travel_start(self, *args, **kwargs):
        self.calls.append("start")
        return {"status": "applied"}

    def feed(self, *args, **kwargs):
        self.calls.append("feed")
        return {"status": "applied", "stars": 1, "exp": 2, "total_exp": 3}

    def hatch(self, *args, **kwargs):
        self.calls.append("hatch")
        return {"status": "applied", "cost": 10, "pets": [], "updated_meta": [], "bag_limit": 99}

    def hatch_result(self, *, operation_id):
        # Mirror the production keyword-only signature so a handler passing
        # operation_id positionally fails here too.
        return None


class _RecordingEffects:
    def __init__(self) -> None:
        self.event_ids: list[str] = []

    def dispatch(self, event_id: str) -> bool:
        self.event_ids.append(event_id)
        return True


class PetApplicationTests(unittest.TestCase):
    def test_claim_and_feed_are_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            with DatabaseUnitOfWork(Path(directory) / "game.db") as uow:
                apply_platform_schema(uow)
                apply_pet_game_operations(uow)
            repository = _Repository()
            app = PetApplication(Path(directory) / "game.db", Path(directory) / "player.db", repository=repository)
            claim = dict(operation_id="pet-claim-1", user_id="u", expected_travel={"pet_uid": "p"}, stone=10, exp=20, items=[], max_goods_num=99)
            first = app.claim_travel(**claim)
            replay = app.claim_travel(**claim)
            self.assertTrue(first.ok and replay.replayed)
            feed = app.feed(operation_id="pet-feed-1", user_id="u", uid="p", item_id=1, count=1, expected=(0, 0, 0), updated=(1, 2, 3))
            self.assertTrue(feed.ok)
            self.assertEqual(repository.calls, ["claim", "feed"])

    def test_committed_claim_reports_compensation_when_effects_read_fails(self):
        from unittest.mock import Mock, patch
        from uuid import uuid4

        from nonebot_plugin_xiuxian_2.compatibility.game_event_effects import LegacyGameEventEffects

        class _EffectsRepository(_Repository):
            def travel_claim(self, *args, **kwargs):
                return {**super().travel_claim(), "effects_event_id": f"pet.travel.effects:{args[0]}"}

        with tempfile.TemporaryDirectory() as directory:
            with DatabaseUnitOfWork(Path(directory) / "game.db") as uow:
                apply_platform_schema(uow)
                apply_pet_game_operations(uow)
            effects = LegacyGameEventEffects(Path(directory) / "game.db", Path(directory) / "player.db", statistics=Mock())
            app = PetApplication(Path(directory) / "game.db", Path(directory) / "player.db", repository=_EffectsRepository(), game_event_effects=effects)
            module = "nonebot_plugin_xiuxian_2.compatibility.game_event_effects"
            with patch(f"{module}.DatabaseUnitOfWork", side_effect=RuntimeError("connection lost")), patch(f"{module}.logger"):
                outcome = app.claim_travel(operation_id=f"pet-claim-{uuid4().hex}", user_id="u", expected_travel={"pet_uid": "p"}, stone=10, exp=20, items=[], max_goods_num=99)
            self.assertTrue(outcome.ok)
            self.assertEqual(outcome.message, "游历奖励已发放，统计和进度正在补偿。")

    def test_invalid_hatch_does_not_call_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = _Repository()
            app = PetApplication(Path(directory) / "game.db", Path(directory) / "player.db", repository=repository)
            with self.assertRaises(Exception):
                app.hatch(operation_id="", user_id="u", expected_stone=1, cost=1, expected_meta=[], pets=[], updated_meta=[], bag_limit=1)
            self.assertEqual(repository.calls, [])


if __name__ == "__main__":
    unittest.main()
