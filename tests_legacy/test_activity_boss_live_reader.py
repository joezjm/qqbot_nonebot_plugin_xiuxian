"""Boss pre-reads reuse a handle while each real settlement uses live state."""
from __future__ import annotations

from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity_state_schema
from nonebot_plugin_xiuxian_2.features.activity import application as activity_application
from nonebot_plugin_xiuxian_2.features.activity.repository import ActivityRepository
from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.infrastructure.database import OperationLedger
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


DatabaseUnitOfWork = uow_module.DatabaseUnitOfWork
FIGHT_DATE = "2026-10-06"


def DatabaseUnitOfWork_MAX_IDLE():
    from nonebot_plugin_xiuxian_2.infrastructure.database import uow as _uow
    return _uow._ConnectionScope.MAX_IDLE

class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 10, 6, 12, tzinfo=tz)


class ActivityBossLiveReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute("INSERT INTO user_xiuxian(user_id,user_name,atk) VALUES('u','Initial',100)")
            uow.execute("INSERT INTO activity_boss_state VALUES('boss',1000,1000,'')")
            uow.execute(
                "INSERT INTO activity_item_inventory(activity_key,user_id,item_id,count) "
                "VALUES('boss','u','flare',2)"
            )
        self.repository = ActivityRepository(self.database)
        self.application = activity_application.ActivityApplication(self.database, repository=self.repository)
        self.owner = uow_module.ReadOnlyConnectionOwner()
        self.writer = uow_module.WriteConnectionOwner()
        self.connections = []
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.addCleanup(self.owner.close)
        self.addCleanup(self.writer.close)
        self.stack.enter_context(patch.object(uow_module, "LIVE_PROJECTION_READ_OWNER", self.owner))
        for module in (uow_module, activity_application):
            self.stack.enter_context(patch.object(module, "STONE_TRAINING_WRITE_OWNER", self.writer))
        self.stack.enter_context(patch.object(activity_config, "load_config", return_value={
            "enabled": True,
            "gameplay_activities": [{
                "key": "boss", "type": "activity_boss", "enabled": True,
                "name": "BossEvent", "boss_name": "Boss", "mode": "both",
                "start_time": "0", "end_time": "\u65e0\u9650", "max_hp": 1000,
                "atk_ratio": 1.0, "hit_hp_cap_ratio": 0.2, "daily_fight_limit": 4,
                "items": [{"id": "flare", "name": "Flare", "cost": 1,
                           "damage_min": 25, "damage_max": 25}],
            }],
        }))
        self.stack.enter_context(patch.object(activity_config, "activity_runtime_state", return_value={
            "ok": True, "features": ["boss"], "multiplier": 1.0,
        }))
        self.stack.enter_context(patch("datetime.datetime", FixedDatetime))

        def connect(*args, **kwargs):
            kwargs["factory"] = ObservedConnection
            connection = REAL_CONNECT(*args, **kwargs)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    def write_external(self, *statements):
        connection = REAL_CONNECT(self.database)
        try:
            for sql, params in statements:
                connection.execute(sql, params)
            connection.commit()
        finally:
            connection.close()

    def row(self, sql, params=()):
        connection = REAL_CONNECT(self.database)
        try:
            return connection.execute(sql, params).fetchone()
        finally:
            connection.close()

    def receipt(self, operation_id):
        return self.row(
            "SELECT damage,hp_left,fight_count,inventory "
            "FROM activity_boss_settlement_operations WHERE operation_id=?",
            (operation_id,),
        )

    def assert_idle_reader(self, reader, transactions):
        readers = [connection for connection in self.connections
                   if "PRAGMA query_only=ON" in connection.statements]
        self.assertEqual([reader], readers)
        self.assertFalse(self.owner._active)
        self.assertFalse(reader.closed)
        self.assertFalse(reader.in_transaction)
        self.assertEqual(transactions, reader.statements.count("BEGIN"))
        self.assertEqual(transactions, reader.commits)
        self.assertEqual(1, reader.statements.count("PRAGMA busy_timeout=30000"))
        self.assertTrue(all(connection.closed for connection in self.connections if connection is not reader))

    def test_cooperative_reads_external_attack_hp_and_quota_on_each_transaction(self):
        self.assertTrue(self.repository._fight_boss(user_id="u", operation_id="coop-first")[0])
        reader = self.connections[0]
        self.assertEqual((100, 900, 1, None), self.receipt("coop-first"))
        self.assert_idle_reader(reader, 1)

        self.write_external(
            ("UPDATE user_xiuxian SET atk=150,user_name='Changed' WHERE user_id='u'", ()),
            ("UPDATE activity_boss_state SET hp_left=600 WHERE activity_key='boss'", ()),
            ("INSERT INTO activity_boss_fight_log(activity_key,user_id,fight_date,source) "
             "VALUES('boss','u',?,'world_boss')", (FIGHT_DATE,)),
        )
        ok, text = self.repository._fight_boss(user_id="u", operation_id="coop-second")
        self.assertTrue(ok, text)
        self.assertIn("Changed", text)
        self.assertEqual((150, 450, 3, None), self.receipt("coop-second"))

        self.write_external((
            "INSERT INTO activity_boss_fight_log(activity_key,user_id,fight_date,source) "
            "VALUES('boss','u',?,'item')", (FIGHT_DATE,),
        ))
        ok, text = self.repository._fight_boss(user_id="u", operation_id="coop-limit")
        self.assertFalse(ok)
        self.assertIn("\u6b21\u6570\u5df2\u7528\u5b8c", text)
        self.assertIsNone(self.receipt("coop-limit"))
        self.assertEqual((450,), self.row("SELECT hp_left FROM activity_boss_state"))
        self.assert_idle_reader(reader, 3)

    def test_item_inventory_depletion_and_replenishment_are_live_between_operations(self):
        action = self.repository._use_boss_item
        self.assertTrue(action(user_id="u", query="Boss Flare", operation_id="item-first")[0])
        reader = self.connections[0]
        self.assertEqual((25, 975, 1, 1), self.receipt("item-first"))
        self.write_external(
            ("UPDATE activity_item_inventory SET count=0 WHERE user_id='u'", ()),
            ("UPDATE activity_boss_state SET hp_left=700 WHERE activity_key='boss'", ()),
        )
        ok, text = action(user_id="u", query="Boss Flare", operation_id="item-empty")
        self.assertFalse(ok)
        self.assertIn("\u4e0d\u8db3", text)
        self.assertIn("0", text)
        self.assertIsNone(self.receipt("item-empty"))
        self.assertEqual((700,), self.row("SELECT hp_left FROM activity_boss_state"))

        self.write_external(("UPDATE activity_item_inventory SET count=3 WHERE user_id='u'", ()))
        ok, text = action(user_id="u", query="Boss Flare", operation_id="item-replenished")
        self.assertTrue(ok, text)
        self.assertEqual((25, 675, 2, 2), self.receipt("item-replenished"))
        self.assertEqual((2,), self.row("SELECT count FROM activity_item_inventory"))
        self.assert_idle_reader(reader, 3)


    def test_explicit_caller_scope_keeps_its_original_key_and_lifetime(self):
        self.assertTrue(self.repository._fight_boss(user_id="u", operation_id="warm-unscoped")[0])
        retained = self.connections[0]
        original_settle = self.repository.boss_settlement.settle_cooperative
        scoped_readers = []

        def settle(**kwargs):
            self.assertFalse(self.owner._active)
            self.assertFalse(retained.closed)
            self.assertFalse(retained.in_transaction)
            with DatabaseUnitOfWork(self.database, read_only=True) as uow:
                scoped = uow.connection
                self.assertIs(scoped, self.connections[-1])
                self.assertIsNot(retained, scoped)
                self.assertNotIn("PRAGMA query_only=ON", scoped.statements)
                self.assertEqual(2, scoped.statements.count("BEGIN"))
                scoped_readers.append(scoped)
            return original_settle(**kwargs)

        with DatabaseUnitOfWork.connection_scope():
            self.assertIsNone(self.owner.when_unscoped())
            with patch.object(self.repository.boss_settlement, "settle_cooperative", side_effect=settle):
                ok, text = self.repository._fight_boss(user_id="u", operation_id="scoped-action")
            self.assertTrue(ok, text)
            self.assertEqual(1, len(scoped_readers))
            # The scoped reader stays idle under its own key until scope exit.
            self.assertFalse(scoped_readers[0].in_transaction)
            scoped_handles = [c for c in self.connections if c is not retained]
            self.assertTrue(scoped_handles)
            self.assertTrue(all(c.closed or not c.in_transaction for c in scoped_handles))
        self.assertTrue(all(c.closed for c in scoped_handles))
        self.assertTrue(scoped_readers[0].closed)
        self.assertFalse(retained.closed)
        self.assertEqual(1, retained.statements.count("BEGIN"))
        self.assertTrue(self.repository._fight_boss(user_id="u", operation_id="after-scope")[0])
        self.assertEqual((100, 700, 3, None), self.receipt("after-scope"))
        self.assert_idle_reader(retained, 2)

    def execute(self, operation_id, *, item=False, **kwargs):
        payload = {
            "action": "activity_boss.use_item_on_boss" if item else "activity_boss.fight_cooperative_boss",
        }
        if item:
            payload["query"] = "Boss Flare"
        return self.application.execute(
            operation_id=operation_id, user_id="u", payload=payload, **kwargs,
        )


    def test_application_item_live_inventory_rejection_and_replay_preserve_ledger_identity(self):
        identity = {"item": "flare", "message": "original"}
        first = self.execute("app-item", item=True, ledger_payload=identity)
        self.assertTrue(first.ok)
        self.assertEqual((25, 975, 1, 1), self.receipt("app-item"))
        self.write_external(
            ("UPDATE activity_item_inventory SET count=0 WHERE user_id='u'", ()),
            ("UPDATE activity_boss_state SET hp_left=700 WHERE activity_key='boss'", ()),
        )
        rejected = self.execute("app-empty", item=True)
        self.assertFalse(rejected.ok)
        self.assertIn("\u4e0d\u8db3", rejected.data["message"])
        self.assertIsNone(self.receipt("app-empty"))
        self.assertEqual((700,), self.row("SELECT hp_left FROM activity_boss_state"))
        self.write_external(("UPDATE activity_item_inventory SET count=3 WHERE user_id='u'", ()))
        self.assertTrue(self.execute("app-refill", item=True).ok)
        self.assertEqual((25, 675, 2, 2), self.receipt("app-refill"))
        replay = self.execute("app-item", item=True, ledger_payload=identity)
        self.assertTrue(replay.replayed)
        self.assertEqual(first.data, replay.data)
        with self.assertRaises(OperationConflictError):
            self.execute("app-item", item=True, ledger_payload={**identity, "message": "changed"})
        self.assertEqual((2,), self.row("SELECT count FROM activity_item_inventory"))
        self.assertEqual((2,), self.row("SELECT COUNT(*) FROM activity_boss_fight_log"))
        self.assertEqual((675,), self.row("SELECT hp_left FROM activity_boss_state"))


    def test_application_explicit_scope_preserves_original_lifetime_and_default_reader_key(self):
        self.assertTrue(self.execute("app-unscoped").ok)
        retained_writer, retained_reader = self.connections
        with DatabaseUnitOfWork.connection_scope():
            self.assertTrue(self.execute("app-scoped").ok)
            self.assertIsNone(self.writer.when_unscoped())
            self.assertIsNone(self.owner.when_unscoped())
            scoped = self.connections[2:]
            # Multi-slot scope: one idle handle per distinct key, reused within
            # the scope, never the retained unscoped handles, closed at exit.
            self.assertTrue(1 <= len(scoped) <= 3)
            self.assertLessEqual(sum(not c.closed for c in scoped), DatabaseUnitOfWork_MAX_IDLE())
            self.assertTrue(all(not c.closed and not c.in_transaction or c.closed for c in scoped))
            self.assertTrue(all(c is not retained_writer and c is not retained_reader for c in scoped))
            self.assertTrue(all("PRAGMA query_only=ON" not in c.statements for c in scoped))
        self.assertTrue(all(c.closed for c in scoped))
        self.assertFalse(retained_writer.closed)
        self.assertFalse(retained_reader.closed)
        self.assertEqual(3, retained_writer.commits)
        self.assertEqual(1, retained_reader.commits)
        self.assertTrue(self.execute("app-after-scope").ok)
        # After the scope, only the retained handles serve; nothing new opens.
        self.assertEqual(2 + len(scoped), len(self.connections))
        self.assertEqual(6, retained_writer.commits)
        self.assertEqual(2, retained_reader.commits)

    def test_application_other_actions_remain_unscoped_and_operation_alias_is_supported(self):
        self.assertTrue(self.execute("app-warm").ok)
        retained = tuple(self.connections)
        other = self.application.execute(operation_id="app-unsupported", user_id="u")
        self.assertFalse(other.ok)
        self.assertEqual(4, len(self.connections))
        self.assertTrue(all(c.closed for c in self.connections[2:]))
        self.assertTrue(all(not c.closed for c in retained))
        outcome = self.application.execute(
            operation_id="app-operation-alias", user_id="u",
            payload={"operation": "activity_boss.fight_cooperative_boss"},
        )
        self.assertTrue(outcome.ok)
        self.assertEqual(4, len(self.connections))
        self.assertEqual((100, 800, 2, None), self.receipt("app-operation-alias"))


if __name__ == "__main__":
    unittest.main()
