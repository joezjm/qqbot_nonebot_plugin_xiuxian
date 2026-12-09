"""Opt-in training scopes retain handles across requests, never transactions."""
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

import nonebot

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init(command_start={"", "/"}, log_level="ERROR")

from nonebot_plugin_xiuxian_2.features.buff import application as buff
from nonebot_plugin_xiuxian_2.features.info import activity_repository
from nonebot_plugin_xiuxian_2.infrastructure.database import AttachedDatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as database
from tests.test_blessed_spot_schema_ownership import Pair
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class ScopedTrainingWriterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "game.db"
        self.create(self.path)
        self.owner = database.WriteConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for module in (database, buff):
            self.stack.enter_context(patch.object(module, "STONE_TRAINING_WRITE_OWNER", self.owner))
        self.addCleanup(self.owner.close)
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    @staticmethod
    def create(path):
        connection = REAL_CONNECT(path)
        try:
            connection.execute("CREATE TABLE sample(value INTEGER)")
            connection.execute("INSERT INTO sample VALUES(0)")
            connection.execute("SELECT 1")
            connection.execute("INSERT INTO user_cd VALUES('u','old')")
            connection.commit()
        finally:
            connection.close()

    def scope(self, path=None):
        return database.DatabaseUnitOfWork.connection_scope(
            write_owner=self.owner, write_database=path or self.path,
        )

    def current(self):
        connection = REAL_CONNECT(self.path)
        try:
            return connection.execute("SELECT value FROM sample").fetchone()[0]
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
