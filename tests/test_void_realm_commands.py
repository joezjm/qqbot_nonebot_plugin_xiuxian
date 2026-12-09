import ast
import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.void_realm.application import VoidRealmApplication
from nonebot_plugin_xiuxian_2.features.void_realm.commands import VoidRealmCommands
from nonebot_plugin_xiuxian_2.features.void_realm.content import EQUIPMENT, EVENTS, IDENTITIES, ITEMS, SKILLS
from nonebot_plugin_xiuxian_2.features.void_realm.map import equipment_instance
from nonebot_plugin_xiuxian_2.features.void_realm.randomness import RandomStreams
from nonebot_plugin_xiuxian_2.features.void_realm.descriptions import equipment_description, item_description, skill_description
from nonebot_plugin_xiuxian_2.features.void_realm.jobs import advance_pending
from nonebot_plugin_xiuxian_2.features.void_realm.schemas import Rejection
from nonebot_plugin_xiuxian_2.features.void_realm.names import DisplayNames
from nonebot_plugin_xiuxian_2.features.void_realm.pvp import VoidRealmPvpApplication
from nonebot_plugin_xiuxian_2.features.void_realm.repository import VoidRealmRepository
from nonebot_plugin_xiuxian_2.features.void_realm.replies import REASONS
from nonebot_plugin_xiuxian_2.features.void_realm.migrations import apply_schema
from nonebot_plugin_xiuxian_2.features.void_realm.interaction_migration import apply_interaction_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="void-commands-")
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.db) as uow:
            apply_schema(uow)
            apply_interaction_schema(uow)
            uow.commit()
        self.repo = VoidRealmRepository(self.db)
        self.now = 1000
        self.pve = VoidRealmApplication(self.repo, clock=lambda: self.now, seed_factory=lambda: "seed")
        self.pvp = VoidRealmPvpApplication(self.repo, clock=lambda: self.now, seed_factory=lambda: "pvp-seed")
        self.commands = VoidRealmCommands(self.pve, self.pvp)
        self.owner = "onebot:bot:10001"
        self.sequence = 0

    def call(self, text, owner=None, operation=None):
        self.sequence += 1
        return self.commands.handle(owner or self.owner, operation or f"message-{self.sequence}", text)

    def assert_rejection(self, reason, text, **kwargs):
        with self.assertRaises(Rejection) as caught:
            self.call(text, **kwargs)
        self.assertEqual(caught.exception.reason, reason)


    def test_known_rejections_have_specific_player_text(self):
        root = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2/features/void_realm"
        reasons = set()
        for path in root.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Rejection" and node.args and isinstance(node.args[0], ast.Constant):
                    reasons.add(node.args[0].value)
        self.assertFalse(reasons - set(REASONS))
        for reason in reasons:
            self.assertNotIn("未知错误", REASONS[reason])
            self.assertNotIn("数据已变化", REASONS[reason])


    def save_view_fixture(self, kind, event=None):
        self.call("开始")
        self.call("选线 A")
        run, version = self.repo.active(self.owner)
        run.map["1"][0]["kind"] = kind
        if event:
            run.map["1"][0]["event"] = event
        with mysql_client.connect(self.db) as conn:
            conn.execute("UPDATE void_realm_runs SET state_json=? WHERE run_id=?", (json.dumps(run.to_dict()), run.id))
        self.call("进入")
        return self.repo.active(self.owner)


