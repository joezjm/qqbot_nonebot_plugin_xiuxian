"""Player projections reuse readers while player state and write checks stay live."""
from collections import OrderedDict
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.info import avatar_repository, profile_repository
from nonebot_plugin_xiuxian_2.features.info.avatar_application import PlayerAvatarApplication
from nonebot_plugin_xiuxian_2.features.info.migrations import (
    apply_avatar_identity_player,
    apply_avatar_initialization_player,
)
from nonebot_plugin_xiuxian_2.features.title import application as title_application
from nonebot_plugin_xiuxian_2.features.title.migrations import apply_title_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import OperationLedger
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


DatabaseUnitOfWork = uow_module.DatabaseUnitOfWork
AvatarRepository = avatar_repository.AvatarStateSqlRepository


class PlayerProjectionReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "player.db"
        self._create_database(self.database)
        self.avatar = AvatarRepository(self.database)
        self.title = title_application.TitleApplication(self.database)
        self.owner = uow_module.ReadOnlyConnectionOwner()
        self.game_owner = uow_module.ReadOnlyConnectionOwner()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for module in (uow_module, avatar_repository, title_application):
            self.stack.enter_context(patch.object(module, "PLAYER_PROJECTION_READ_OWNER", self.owner))
        for module in (uow_module, profile_repository):
            self.stack.enter_context(patch.object(module, "LIVE_PROJECTION_READ_OWNER", self.game_owner))
        self.stack.enter_context(patch.object(AvatarRepository, "_schema_cache", OrderedDict()))
        self.addCleanup(self.owner.close)
        self.addCleanup(self.game_owner.close)
        self.connections = []

        def connect(*args, **kwargs):
            connection = REAL_CONNECT(*args, **kwargs, factory=ObservedConnection)
            self.connections.append(connection)
            return connection

        self.stack.enter_context(patch("mysql_client.connect", side_effect=connect))

    @staticmethod
    def _create_database(database, active_id="main"):
        with DatabaseUnitOfWork(database) as uow:
            apply_avatar_identity_player(uow)
            apply_avatar_initialization_player(uow)
            apply_title_schema(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute(
                "INSERT INTO avatar(user_id,main_id,avatar_id,active_id,create_time) "
                "VALUES('main','main','avatar',?,'2026-10-02 00:00:00')",
                (active_id,),
            )
            uow.execute("INSERT INTO title VALUES('main','[\"1\",\"2\"]','1')")


class AvatarMetadataCacheTests(unittest.TestCase):
    def test_lru_keeps_false_results_touches_hits_and_is_bounded_without_database_fixtures(self):
        class MetadataReader:
            def __init__(self, index):
                self.database_identity = ("/metadata/player.db", 7, index)

            def query_one(self, sql):
                if sql != "PRAGMA schema_version":
                    raise AssertionError(sql)
                return {"schema_version": 17}

        database = Path("/metadata/player.db")
        with patch.object(AvatarRepository, "_schema_cache", OrderedDict()) as cache:
            with patch.object(AvatarRepository, "_schema_ready", side_effect=lambda uow: uow.database_identity[-1] != 0) as ready:
                for index in range(64):
                    self.assertEqual(index != 0, AvatarRepository._cached_schema_ready(MetadataReader(index), database))
                first = (*MetadataReader(0).database_identity, 17)
                second = (*MetadataReader(1).database_identity, 17)
                self.assertFalse(AvatarRepository._cached_schema_ready(MetadataReader(0), database))
                self.assertEqual(64, ready.call_count)
                self.assertEqual(first, next(reversed(cache)))
                self.assertTrue(AvatarRepository._cached_schema_ready(MetadataReader(64), database))
                self.assertEqual(65, ready.call_count)
                self.assertEqual(64, len(cache))
                self.assertIn(first, cache)
                self.assertNotIn(second, cache)
                self.assertTrue(all(key[:2] == (str(database), 7) and key[-1] == 17 for key in cache))
