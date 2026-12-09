import json
from tests import mysql_client
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import tests.test_void_realm_commands as fixtures
from nonebot_plugin_xiuxian_2.features.void_realm.battle import Battle, retreat_probability
from nonebot_plugin_xiuxian_2.features.void_realm.commands import VoidRealmCommands, definition
from nonebot_plugin_xiuxian_2.features.void_realm.content import EQUIPMENT, IDENTITIES, ITEMS, SKILLS
from nonebot_plugin_xiuxian_2.features.void_realm.map import equipment_instance
from nonebot_plugin_xiuxian_2.features.void_realm.randomness import RandomStreams
from nonebot_plugin_xiuxian_2.features.void_realm.schemas import Rejection
from nonebot_plugin_xiuxian_2.features.void_realm.route_map import project_route_map
from nonebot_plugin_xiuxian_2.features.void_realm.screens import run_screen


class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.CommandTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def save(self, run):
        with mysql_client.connect(self.f.db) as conn:
            conn.execute("UPDATE void_realm_runs SET state_json=? WHERE run_id=?", (json.dumps(run.to_dict()), run.id))

    def dump(self):
        with mysql_client.connect(self.f.db) as conn:
            return list(conn.iterdump())


    def battle_fixture(self):
        self.f.call("开始")
        self.f.call("选线 A")
        self.f.call("进入")
        run, _ = self.f.repo.active(self.f.owner)
        for actor in run.battle.actors:
            actor.base["max_hp"] = 10000
            actor.hp = 9000
            actor.base["attack"] = 1
            actor.base["max_energy"] = 100
            actor.energy = 40
        run.actor.skills = {"vr_sk_thorn": 1, "vr_sk_star_charge": 1}
        self.save(run)
        return run


