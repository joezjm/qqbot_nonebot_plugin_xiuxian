"""Retained impart readers keep attributes, exact balances and failures live."""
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

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.impart import repository as impart_repository
from nonebot_plugin_xiuxian_2.features.impart.application import ImpartApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as database
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


class ImpartProjectionReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "impart.db"
        self._create_database(self.path)
        self.repository = impart_repository.ImpartRepository(self.path)
        self.application = ImpartApplication(self.path)
        self.owner = database.ReadOnlyConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.addCleanup(self.owner.close)
        for module in (database, impart_repository):
            self.stack.enter_context(patch.object(module, "IMPART_PROJECTION_READ_OWNER", self.owner))
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    @staticmethod
    def _create_database(path, *, bonus=0.25):
        connection = REAL_CONNECT(path)
        try:
            connection.execute(
                "SELECT 1"


            )
            connection.execute(
                "INSERT INTO xiuxian_impart(rowid,user_id,impart_atk_per,stone_num,stone_num_exact) "
                "VALUES(159,'u',?,7,'7')", (bonus,),
            )
            connection.commit()
        finally:
            connection.close()

    def write(self, sql, params=()):
        connection = REAL_CONNECT(self.path)
        try:
            connection.execute(sql, params)
            connection.commit()
        finally:
            connection.close()


