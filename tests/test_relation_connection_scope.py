"""Live relation handlers reuse readers without holding transactions over replies."""
from contextlib import ExitStack
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from nonebot_plugin_xiuxian_2.features.info import profile_repository
from nonebot_plugin_xiuxian_2.features.info.profile_repository import PlayerProfileSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as database
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import _CONNECTION_SCOPE
from tests.test_relationship_display_reads import modules
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class RelationConnectionScopeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "game.db"
        connection = REAL_CONNECT(self.database)
        try:
            connection.execute("SELECT 1"
)
            connection.executemany("INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?)", [
                (1, "m", "Self", "R1", 100, 200), (2, "p", "Partner", "R2", b"1208925819614629174706177", 300),
            ])
            connection.commit()
        finally:
            connection.close()
        self.repository = PlayerProfileSqlRepository(self.database)
        self.connections = []
        self.partner, _, _ = modules()
        self.owner = database.ReadOnlyConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.addCleanup(self.owner.close)
        for module in (database, profile_repository):
            self.stack.enter_context(patch.object(module, "LIVE_PROJECTION_READ_OWNER", self.owner))

    def connect(self, *args, **kwargs):
        connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
        self.connections.append(connection)
        return connection

    def external_name(self, name):
        connection = REAL_CONNECT(self.database)
        try:
            connection.execute("UPDATE user_xiuxian SET user_name=? WHERE user_id='p'", (name,))
            connection.commit()
        finally:
            connection.close()

    def assert_no_active_transaction(self):
        self.assertFalse(self.owner._active)
        self.assertTrue(all(not connection.in_transaction for connection in self.connections
                            if not connection.closed))

    def boundaries(self, stack, *, registered=True, expected_scope=None):
        from nonebot.exception import FinishedException
        from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils

        async def assign(**kwargs):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            return kwargs["bot"], "group"

        async def send(*args, **kwargs):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope, "handler must preserve the caller's scope")
            self.assert_no_active_transaction()
            return None

        async def finish():
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            raise FinishedException

        def check(event):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            own = self.repository.get_user_profile("m", raise_errors=True)
            return registered, own, "unregistered"

        stack.enter_context(patch("mysql_client.connect", side_effect=self.connect))
        stack.enter_context(patch.object(self.partner, "assign_bot", side_effect=assign))
        stack.enter_context(patch.object(self.partner, "check_user", side_effect=check))
        sender = stack.enter_context(patch.object(self.partner, "handle_send", new=AsyncMock(side_effect=send)))
        failure = stack.enter_context(patch.object(utils, "handle_send", new=AsyncMock(side_effect=send)))
        for matcher in (self.partner.my_partner, self.partner.my_mentor):
            stack.enter_context(patch.object(matcher, "finish", side_effect=finish))
        stack.enter_context(patch.object(self.partner, "get_user_profile", side_effect=self.repository.get_user_profile))
        stack.enter_context(patch.object(self.partner, "get_user_display_profiles_by_ids",
                                        side_effect=self.repository.get_user_display_profiles_by_ids))
        manager = Mock()

        def statistics(*args):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            return {}

        def remaining(actor):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            return 1

        def cooldown(*args, **kwargs):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            return 0

        manager.get_fields.side_effect = statistics
        stack.enter_context(patch.object(self.partner, "_player_data_manager", return_value=manager))
        stack.enter_context(patch.object(self.partner, "_get_remaining_mentor_transmission", side_effect=remaining))
        stack.enter_context(patch.object(self.partner, "_cooldown_remaining", side_effect=cooldown))

        def pending(actor):
            self.assertIs(_CONNECTION_SCOPE.get(), expected_scope)
            self.assert_no_active_transaction()
            return 2

        stack.enter_context(patch.object(self.partner, "_count_pending_mentor_invites", side_effect=pending))
        return sender, failure

    def assert_idle(self, *, expected=1):
        self.assertEqual(expected, len(self.connections))
        self.assertFalse(self.connections[-1].closed)
        self.assert_no_active_transaction()
        self.assertIsNone(_CONNECTION_SCOPE.get())


