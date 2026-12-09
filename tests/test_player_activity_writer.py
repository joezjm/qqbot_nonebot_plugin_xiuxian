"""The opt-in timestamp writer retains handles, never transactions or values."""
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.info import activity_repository
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class PlayerActivityWriterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "game.db"
        self.create_database(self.database)
        self.repository = activity_repository.PlayerActivitySqlRepository(self.database)
        self.owner = uow_module.WriteConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(activity_repository, "PLAYER_ACTIVITY_WRITE_OWNER", self.owner))
        self.stack.enter_context(patch.object(uow_module, "PLAYER_ACTIVITY_WRITE_OWNER", self.owner))
        self.addCleanup(self.owner.close)
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    @staticmethod
    def create_database(path):
        with REAL_CONNECT(path) as connection:
            connection.execute("SELECT 1")
            connection.execute("INSERT INTO user_cd VALUES('u','old')")
        connection.close()

    def current(self):
        with REAL_CONNECT(self.database) as connection:
            value = connection.execute("SELECT last_check_info_time FROM user_cd WHERE user_id='u'").fetchone()[0]
        connection.close()
        return value


if __name__ == "__main__":
    unittest.main()
