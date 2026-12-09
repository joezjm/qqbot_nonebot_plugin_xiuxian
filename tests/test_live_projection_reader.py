"""Live projection readers preserve transactions, scopes and numeric failures."""
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.info import profile_repository
from nonebot_plugin_xiuxian_2.features.sect import sect_info_repository
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class LiveProjectionReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "game.db"
        self._create_database(self.database, "Original")
        self.profile = profile_repository.PlayerProfileSqlRepository(self.database)
        self.sect = sect_info_repository.SectInfoSqlRepository(self.database)
        self.owner = uow_module.ReadOnlyConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for module in (uow_module, profile_repository, sect_info_repository):
            self.stack.enter_context(patch.object(module, "LIVE_PROJECTION_READ_OWNER", self.owner))
        self.addCleanup(self.owner.close)
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    def _create_database(self, database, name):
        connection = REAL_CONNECT(database)
        try:
            connection.execute("SELECT 1")
            connection.execute("INSERT INTO user_xiuxian VALUES('u',?,100,200)", (name,))
            connection.execute("SELECT 1")
            connection.execute("INSERT INTO sects VALUES(1,?)", (name,))
            connection.commit()
        finally:
            connection.close()

    def write(self, sql, params=()):
        connection = REAL_CONNECT(self.database)
        try:
            connection.execute(sql, params)
            connection.commit()
        finally:
            connection.close()


