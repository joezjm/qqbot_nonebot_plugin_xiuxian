import json
from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.void_realm.application import VoidRealmApplication
from nonebot_plugin_xiuxian_2.features.void_realm.content import EQUIPMENT, EVENTS, GRADES, SKILL_CODES
from nonebot_plugin_xiuxian_2.features.void_realm.map import equipment_instance
from nonebot_plugin_xiuxian_2.features.void_realm.schemas import Rejection
from nonebot_plugin_xiuxian_2.features.void_realm.randomness import RandomStreams
from nonebot_plugin_xiuxian_2.features.void_realm.repository import VoidRealmRepository
from nonebot_plugin_xiuxian_2.features.void_realm.run import Run, new_run, transition
from nonebot_plugin_xiuxian_2.features.void_realm.migrations import apply_schema
from nonebot_plugin_xiuxian_2.features.void_realm.interaction_migration import apply_interaction_schema
from nonebot_plugin_xiuxian_2.features.void_realm.strategy import automatic_action
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def step(run, command, **args):
    return transition(run, command, args)[0]


def at_node(kind, event=None):
    run, _ = new_run("run", "owner", "seed")
    run = step(run, "route", route="A")
    if event:
        run.map["1"][0]["event"] = event
    run.map["1"][0]["kind"] = kind
    return step(run, "enter")


class RunTests(unittest.TestCase):
    def test_start_single_identity_only_special_and_initial_three_items(self):
        run, gains = new_run("run", "owner", "seed")
        self.assertEqual(len(run.actor.skills), 1)
        self.assertEqual(sum(run.actor.items.values()), 3)
        self.assertEqual(len([e for e in run.actor.equipment if e]), 3)
        self.assertEqual(len([g for g in gains if g.kind == "identity"]), 1)
        self.assertEqual(run.coin, 40)

    def test_all_accident_options_execute_or_open_actual_reward_battle(self):
        for event in EVENTS.values():
            if event.kind != "accident":
                continue
            for choice in (1, 2):
                with self.subTest(event=event.id, choice=choice):
                    run = at_node("accident", event.id)
                    before = run.to_dict()
                    updated, _ = transition(run, "accident", {"choice": choice})
                    self.assertNotEqual(updated.phase, "accident")
                    self.assertEqual(run.to_dict(), before)
                    if updated.phase == "battle":
                        self.assertEqual(updated.battle.enemy_definition, "vr_m_stone")
                        self.assertEqual(updated.battle.tier, "accident")
                    if updated.phase == "reward":
                        self.assertTrue(updated.node_state["offer"])

    def test_all_encounter_services_and_free_choices_are_actual(self):
        for event in EVENTS.values():
            if event.kind != "encounter":
                continue
            for choice, option in enumerate(event.options, 1):
                with self.subTest(event=event.id, choice=choice):
                    run = at_node("encounter", event.id)
                    run.actor.next_effects["poison"] = {"count": 2}
                    instance = run.actor.equipment[0]["id"]
                    updated, gains = transition(run, "event", {"choice": choice, "equipment": instance})
                    if option.op == "grade_up":
                        self.assertEqual(updated.actor.equipment[0]["grade"], "ling")
                        self.assertEqual(gains[0].rank, 2)
                    elif option.op in ("theme_books", "supply", "stage_potion", "item"):
                        self.assertEqual(updated.phase, "reward")
                        updated = step(updated, "take", choice=1)
                        self.assertEqual(updated.phase, "event")
                    else:
                        self.assertEqual(updated.phase, "event")
                    self.assertTrue(updated.node_state["free_used"])
                    with self.assertRaises(Rejection) as caught:
                        step(updated, "event", choice=choice)
                    self.assertEqual(caught.exception.reason, "event_choice_already_used")
                    self.assertEqual(step(updated, "leave").depth, 2)

    def test_upgrade_prices_stage_limits_real_gain_and_no_hp_energy_refill(self):
        run = at_node("encounter", "vr_ev_spring")
        skill = next(iter(run.actor.skills))
        run.coin = 1000
        run.actor.hp, run.actor.energy = 13, 1
        gains_all = []
        for stage, levels in ((1, (2, 3)), (2, (4,)), (3, (5,))):
            run.stage = stage
            run.routes[str(stage)] = "A"
            for level in levels:
                run, gains = transition(run, "upgrade", {"skill": skill})
                self.assertEqual(run.actor.skills[skill], level)
                gains_all.extend(gains)
            with self.assertRaises(Rejection) as caught:
                step(run, "upgrade", skill=skill)
            self.assertEqual(caught.exception.reason, "skill_stage_locked")
        self.assertEqual(run.coin, 918)
        self.assertEqual((run.actor.hp, run.actor.energy), (13, 1))
        self.assertEqual([g.rank for g in gains_all], [2, 3, 4, 5])

    def test_skill_slots_full_only_new_book_sale_no_forgetting(self):
        run = at_node("fortune")
        special = next(iter(run.actor.skills))
        extras = [s for s in SKILL_CODES.values() if s != special][:3]
        run.actor.skills.update({s: 1 for s in extras})
        new = next(s for s in SKILL_CODES.values() if s not in run.actor.skills)
        run.node_state["offer"][0] = {"kind": "book", "definition": new}
        received, gains = transition(run, "take", {"choice": 1})
        self.assertEqual(gains[0].definition, new)
        book = received.books[0]["id"]
        with self.assertRaises(Rejection) as caught:
            step(received, "learn", book=book)
        self.assertEqual(caught.exception.reason, "extra_skill_slots_full")
        before = dict(received.actor.skills)
        sold = step(received, "sell_book", book=book)
        self.assertEqual(sold.actor.skills, before)
        self.assertEqual(sold.coin - received.coin, 6)
        self.assertFalse(sold.books)

    def test_full_book_bag_instant_sale_gains_l1_abandon_does_not_unlock(self):
        run = at_node("fortune")
        run.books = [{"id": str(i), "definition": SKILL_CODES["S21"]} for i in range(6)]
        sold, gains = transition(run, "take", {"choice": 1, "mode": "sell"})
        self.assertEqual(len(sold.books), 6)
        self.assertEqual(gains[0].kind, "skill")
        abandoned, gains = transition(run, "take", {"choice": 1, "mode": "abandon"})
        self.assertEqual(gains, [])
        self.assertEqual(abandoned.coin, run.coin + 4)

    def test_shop_twelve_stock_prices_sold_refresh_and_full_bag_rollback(self):
        run = at_node("shop")
        self.assertEqual(len(run.node_state["stock"]), 12)
        run.coin = 1000
        before = run.to_dict()
        run.actor.items = {"vr_it_hp_25": 12}
        with self.assertRaises(Rejection) as caught:
            step(run, "buy", stock="5")
        self.assertEqual(caught.exception.subject, "items")
        self.assertEqual(run.coin, 1000)
        run.actor.items = {}
        run = step(run, "buy", stock="1")
        run = step(run, "buy", stock="5")
        counts = [s["stock"] for s in run.node_state["stock"]]
        refreshed = step(run, "refresh")
        self.assertEqual([s["stock"] for s in refreshed.node_state["stock"]], counts)
        self.assertEqual(refreshed.node_state["stock"][0]["stock"], 0)
        with self.assertRaises(Rejection):
            step(refreshed, "refresh")

    def test_noncombat_equip_and_use_at_pending_reward_no_reroll_or_heal(self):
        run = at_node("fortune")
        frozen = json.dumps(run.node_state["offer"], sort_keys=True)
        instance = equipment_instance(run.rng, "gear", "vr_eq_guard_charm", "ling")
        run.equipment_bag.append(instance)
        run.actor.hp = 30
        updated = step(run, "equip", equipment="gear", slot=3)
        self.assertEqual(updated.actor.hp, 30)
        self.assertEqual(json.dumps(updated.node_state["offer"], sort_keys=True), frozen)
        updated = step(updated, "use", item="vr_it_hp_25")
        self.assertEqual(updated.phase, "reward")
        self.assertEqual(json.dumps(updated.node_state["offer"], sort_keys=True), frozen)
        with self.assertRaises(Rejection) as caught:
            step(updated, "equip", equipment=updated.actor.equipment[3]["id"], slot=4)
        self.assertEqual(caught.exception.reason, "equipment_missing")

    def test_battle_actor_is_single_authority_and_equipment_frozen(self):
        run = at_node("normal")
        payload = run.to_dict()
        self.assertIsNone(payload["player"])
        self.assertIsNotNone(payload["battle"]["actors"][0])
        with self.assertRaises(Rejection) as caught:
            step(run, "unequip", slot=0)
        self.assertEqual(caught.exception.reason, "battle_equipment_frozen")
        restored = Run.from_dict(json.loads(json.dumps(payload)))
        self.assertEqual(restored.to_dict(), payload)

    def test_end_from_hardcontrol_retains_no_unclaimed_rewards_or_pve_resources(self):
        run = at_node("normal")
        run.actor.statuses["control"] = {"kind": "stun"}
        ended, gains = transition(run, "end", {"confirmed": True})
        self.assertEqual(ended.phase, "terminal")
        self.assertEqual(ended.coin, 0)
        self.assertIsNone(ended.player)
        self.assertIsNone(ended.battle)
        self.assertEqual(gains, [])
        self.assertIsNone(ended.summary["score"])

    def test_three_round_complete_normal_and_risk_flow_with_real_engine(self):
        # A strong isolated build makes route/state coverage deterministic;
        # this is not a balance or ordinary-start survivability claim.
        run, _ = new_run("run", "owner", "full-flow")
        run.actor.base["max_hp"] = 10000
        run.actor.hp = 10000
        run.actor.base["attack"] = 100
        while run.phase != "terminal":
            if run.phase == "route":
                run = step(run, "route", route=("A", "C", "B")[run.stage - 1])
            elif run.phase == "branch":
                run = step(run, "branch", side="left")
            elif run.phase == "node":
                run = step(run, "enter")
            elif run.phase == "battle":
                run = step(run, "act", **automatic_action(run.battle, 0))
            elif run.phase == "reward":
                run = step(run, "take", choice=1, mode="sell" if run.node_state["offer"][0]["kind"] == "book" else "abandon")
            elif run.phase in ("event", "shop"):
                run = step(run, "leave")
            elif run.phase == "accident":
                event = EVENTS[run.node["event"]]
                run = step(run, "accident", choice=2 if event.id in ("vr_ev_vials", "vr_ev_mirror_chest", "vr_ev_falling_star", "vr_ev_sealed_gate") else 1)
            else:
                self.fail(run.phase)
            run = Run.from_dict(json.loads(json.dumps(run.to_dict())))
        self.assertEqual(run.summary["result"], "clear")
        self.assertEqual(run.summary["counts"]["resolved"], 30)
        self.assertEqual(run.summary["counts"]["stage_boss"], 3)
        self.assertEqual(run.summary["counts"]["route_boss"], 1)
        self.assertEqual(run.summary["risk_stages"], 1)
        self.assertEqual(run.summary["titles"], ["vr_title_three_gates"])


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="void-realm-")
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.db) as uow:
            apply_schema(uow)
            apply_interaction_schema(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('unrelated','12345')")
            uow.commit()
        self.repo = VoidRealmRepository(self.db)
        self.now = 1000
        self.app = VoidRealmApplication(self.repo, clock=lambda: self.now, seed_factory=lambda: "seed")

    def execute(self, command, args=None, operation=None, owner="onebot:bot:user"):
        current = self.repo.active(owner)
        run_id, version = (current[0].id, current[1]) if current else ("", 0)
        return self.app.execute(owner, operation or f"op-{command}-{version}", command, args,
                                run_id=run_id, version=version, issued_at=self.now)

    def projection(self):
        with mysql_client.connect(self.db) as conn:
            return {table: conn.execute(f"SELECT * FROM {table} ORDER BY 1,2").fetchall()
                    for table in ("void_realm_runs", "void_realm_catalog", "void_realm_operations", "user_xiuxian")}


if __name__ == "__main__":
    unittest.main()
