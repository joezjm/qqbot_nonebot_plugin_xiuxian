import json
from tests import mysql_client
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.void_realm.application import VoidRealmApplication
from nonebot_plugin_xiuxian_2.features.void_realm.content import IDENTITIES, SKILL_CODES
from nonebot_plugin_xiuxian_2.features.void_realm.schemas import Rejection
from nonebot_plugin_xiuxian_2.features.void_realm.pvp import (
    VoidRealmPvpApplication, build_actor, default_build, replay_match, validate_build,
)
from nonebot_plugin_xiuxian_2.features.void_realm.repository import VoidRealmRepository
from nonebot_plugin_xiuxian_2.features.void_realm.run import Gain
from nonebot_plugin_xiuxian_2.features.void_realm.migrations import apply_schema
from nonebot_plugin_xiuxian_2.features.void_realm.interaction_migration import apply_interaction_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class PvpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="void-pvp-")
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.db) as uow:
            apply_schema(uow)
            apply_interaction_schema(uow)
            uow.commit()
        self.repo = VoidRealmRepository(self.db)
        self.now = 1000
        self.pvp = VoidRealmPvpApplication(self.repo, clock=lambda: self.now, seed_factory=lambda: "pvp-seed")
        self.pve = VoidRealmApplication(self.repo, clock=lambda: self.now, seed_factory=lambda: "seed")
        self.left, self.right = "onebot:bot:left", "onebot:bot:right"
        for owner in (self.left, self.right):
            self.pve.execute(owner, "start", "start", issued_at=1000)
            build = default_build(self.repo.catalog(owner))
            self.pvp.execute(owner, "build", "save_build", {"build": build}, issued_at=1000)

    def start_match(self):
        invite = self.pvp.execute(self.left, "invite", "invite", {"target": self.right}, version=1, issued_at=1000)
        invite_id = invite["invite_id"]
        self.pvp.execute(self.right, "accept", "accept", {"invite": invite_id}, version=1, issued_at=1000)
        started = self.pvp.execute(self.left, "confirm", "confirm", {"invite": invite_id}, version=2, issued_at=1000)
        return started["match_id"]

    def test_build_only_catalog_levels_fixed_special_no_raw_stats(self):
        catalog = self.repo.catalog(self.left)
        build = default_build(catalog)
        self.assertEqual(validate_build(build, catalog), build)
        broken = deepcopy(build)
        broken["special_level"] = 5
        with self.assertRaises(Rejection) as caught:
            validate_build(broken, catalog)
        self.assertEqual(caught.exception.reason, "pvp_skill_stage_not_unlocked")
        broken = deepcopy(build)
        broken["attack"] = 1000
        with self.assertRaises(Rejection) as caught:
            validate_build(broken, catalog)
        self.assertEqual(caught.exception.reason, "pvp_build_structure_invalid")
        broken = deepcopy(build)
        broken["extras"] = [{"skill": build["skill_order"][0], "level": 1}]
        with self.assertRaises(Rejection) as caught:
            validate_build(broken, catalog)
        self.assertEqual(caught.exception.reason, "pvp_duplicate_skill")

    def test_snapshot_no_pve_hp_inventory_permanent_or_equipment_affix(self):
        build = default_build(self.repo.catalog(self.left))
        actor = build_actor(build, "test", "旅人")
        self.assertEqual(actor.hp, actor.stats()["max_hp"])
        self.assertEqual(actor.energy, 3)
        self.assertFalse(actor.permanent)
        self.assertFalse(actor.next_effects)
        self.assertFalse(actor.items)

    def test_invite_accept_confirm_auto_finish_resume_replay_no_pve_writes(self):
        pve_before = [self.repo.active(owner)[0].to_dict() for owner in (self.left, self.right)]
        match_id = self.start_match()
        frozen, version = self.pvp.match(self.left, match_id)
        self.assertEqual(version, 1)
        self.assertEqual(len(self.pvp.pending()), 1)
        original_initial = deepcopy(frozen["initial_battle"])
        while not frozen["result"]:
            self.pvp.execute(self.left, f"tick-{version}", "tick", {"match": match_id}, version=version)
            self.pvp = VoidRealmPvpApplication(VoidRealmRepository(self.db), clock=lambda: self.now)
            frozen, version = self.pvp.match(self.left, match_id)
            self.assertEqual(replay_match(frozen).to_dict(), frozen["battle"])
        self.assertEqual(frozen["initial_battle"], original_initial)
        self.assertIn(frozen["result"], ("won", "loss", "draw"))
        self.assertFalse(self.pvp.pending())
        self.assertIsNone(self.pvp.match(self.left))
        self.assertEqual([self.repo.active(owner)[0].to_dict() for owner in (self.left, self.right)], pve_before)


if __name__ == "__main__":
    unittest.main()
