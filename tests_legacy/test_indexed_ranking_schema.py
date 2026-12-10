"""Index evidence is bounded schema metadata; live rank values stay in SQLite."""

from dataclasses import replace
from pathlib import Path
from tests import mysql_client
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.core.numeric import sqlite_int_compare
from nonebot_plugin_xiuxian_2.features.base.indexed_ranking import (
    ARENA_SCORE_ORDER_INDEX,
    TRAINING_RANK_INDEXES,
    indexed_personal_rank,
    rank_index_available,
)
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache


class IndexedRankingSchemaTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "player.db"
        self.spec = TRAINING_RANK_INDEXES["points"]
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("DROP TABLE training")
            uow.execute(self.spec.create_sql)

    def available(self, *, unique=True):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return rank_index_available(uow, self.database, self.spec, require_unique_user=unique)


    def test_unknown_identity_semantics_never_enable_deduplication_shortcut(self):
        shapes = (
            ("user_id TEXT,points,completed", ""),
            ("user_id TEXT,points,completed", "CREATE UNIQUE INDEX partial_identity ON training(user_id) WHERE points>0"),
            ("user_id TEXT COLLATE NOCASE,points,completed", "CREATE UNIQUE INDEX binary_identity ON training(user_id COLLATE BINARY)"),
            ("user_id TEXT PRIMARY KEY,points,completed,rowid INTEGER", ""),
        )
        for columns, identity in shapes:
            with self.subTest(columns=columns, identity=identity):
                with DatabaseUnitOfWork(self.database) as uow:
                    uow.execute("DROP TABLE training")
                    uow.execute("DROP TABLE training")
                    if identity:
                        uow.execute(identity)
                    uow.execute(self.spec.create_sql)
                self.assertFalse(self.available())


    def test_only_controlled_specifications_and_schemas_are_accepted(self):
        invalid = ((replace(self.spec, table="training; SELECT 1"), "main"),
                   (self.spec, "temp"))
        for spec, schema in invalid:
            with self.subTest(spec=spec, schema=schema):
                with self.assertRaises(ValueError):
                    rank_index_available(None, self.database, spec, schema=schema)
        with self.assertRaises(ValueError):
            indexed_personal_rank(None, ARENA_SCORE_ORDER_INDEX, "u")


class ExactRankMigrationRoutingTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
