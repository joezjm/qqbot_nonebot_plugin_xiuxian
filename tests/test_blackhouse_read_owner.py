"""Retained blacklist readers keep live transaction and lifecycle boundaries."""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.admin.blackhouse_repository import AdminBlackhouseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module
from tests.test_admin_blackhouse_status import prepare_database
from tests.test_uow_connection_scope import ObservedConnection


REAL_CONNECT = mysql_client.connect
DatabaseUnitOfWork = uow_module.DatabaseUnitOfWork
ReadOnlyConnectionOwner = uow_module.ReadOnlyConnectionOwner


class BlackhouseReadOwnerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "game.db"
        prepare_database(self.database)
        self.owner = ReadOnlyConnectionOwner()
        self.connections = []
        self.open_arguments = []
        owner_patch = patch.object(AdminBlackhouseSqlRepository, "_read_owner", self.owner)
        schema_patch = patch.object(AdminBlackhouseSqlRepository, "_schema_cache", OrderedDict())
        owner_patch.start()
        schema_patch.start()
        self.addCleanup(owner_patch.stop)
        self.addCleanup(schema_patch.stop)
        self.addCleanup(self.owner.close)

        def connect(*args, **kwargs):
            self.open_arguments.append((args, dict(kwargs)))
            kwargs["factory"] = ObservedConnection
            connection = REAL_CONNECT(*args, **kwargs)
            self.connections.append(connection)
            return connection

        connect_patch = patch.object(uow_module.sqlite3, "connect", side_effect=connect)
        connect_patch.start()
        self.addCleanup(connect_patch.stop)

    def _read(self, database=None, **kwargs):
        return DatabaseUnitOfWork(database or self.database, read_only=True,
                                  read_owner=self.owner, **kwargs)

    def _write(self, sql, params=()):
        connection = REAL_CONNECT(self.database)
        try:
            connection.execute(sql, params)
            connection.commit()
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
