from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import random
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.core.numeric import sqlite_int_sort_key
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import run_core_migrations
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import ProcessReadCache, process_read_cache, shared_snapshot_key
from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage


class ExactRankRangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "rank.db"
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        self.values = [None, "invalid", "-1000000000000000000000000000000", -5,
                       0, "0e2", 2, "2.0", "1e3", 1000, b"1000000000000000000000000000001"]
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.executemany("INSERT INTO user_xiuxian(user_id,exp,stone) VALUES(?,?,?)",
                             [(str(index), value, value) for index, value in enumerate(self.values)])
        run_core_migrations(self.database)

    @contextmanager
    def handle(self):
        with db_backend.connection(self.database) as conn:
            @contextmanager
            def connection():
                yield conn
            yield SimpleNamespace(database_path=self.database, _repository_read_connection=connection), conn

    def rank(self, handle, user):
        return XiuxianDateManage.get_exp_and_stone_ranks(handle, str(user))


class SnapshotCeilingTests(unittest.TestCase):
    def test_matching_is_bounded_by_namespace_identity_generation_ttl_and_invalidation(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "rank.db"
            database.touch()
            now = [0]
            cache = ProcessReadCache(max_entries=3, clock=lambda: now[0])
            prefix = shared_snapshot_key(database, "exact", "exp", 1)
            for value in (b"2", b"4", b"6"):
                cache.get_or_load((*prefix, value), database_path=database, ttl=10,
                                  snapshot=True, loader=lambda value=value: [value])
            found = cache.get_snapshot_ceiling(prefix, b"3", database_path=database)
            self.assertEqual((b"4", [b"4"]), found)
            found[1].append("caller mutation")
            self.assertEqual((b"4", [b"4"]), cache.get_snapshot_ceiling(prefix, b"3", database_path=database))
            self.assertIsNone(cache.get_snapshot_ceiling(prefix, b"9", database_path=database))
            cache.get_or_load((*prefix, b"8"), database_path=database, ttl=10,
                              snapshot=True, loader=lambda: [b"8"])
            self.assertEqual(1, cache.stats()["evictions"])
            self.assertEqual((b"4", [b"4"]), cache.get_snapshot_ceiling(prefix, b"1", database_path=database))
            for other in (shared_snapshot_key(database, "exact", "stone", 1),
                          shared_snapshot_key(database, "exact", "exp", 2)):
                self.assertIsNone(cache.get_snapshot_ceiling(other, b"3", database_path=database))
            replacement = Path(temp) / "replacement.db"
            replacement.touch()
            replacement.replace(database)
            self.assertIsNone(cache.get_snapshot_ceiling(shared_snapshot_key(database, "exact", "exp", 1), b"3", database_path=database))
            now[0] = 11
            self.assertIsNone(cache.get_snapshot_ceiling(prefix, b"3", database_path=database))
            now[0] = 0
            cache.invalidate_snapshot_database(database)
            self.assertIsNone(cache.get_snapshot_ceiling(prefix, b"3", database_path=database))
            self.assertLessEqual(cache.stats()["entries"], 3)

    def test_ceiling_does_not_cross_snapshot_database_or_dependency_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            database, dependency = Path(temp) / "main.db", Path(temp) / "other.db"
            prefix, cache = ("same",), ProcessReadCache()
            for path, snapshot, dependencies, value in (
                (database, False, (), b"1"), (dependency, True, (), b"2"),
                (database, True, (dependency,), b"3"),
            ):
                cache.get_or_load((*prefix, value), database_path=path, ttl=10,
                                  snapshot=snapshot, dependency_databases=dependencies, loader=lambda: 7)
            self.assertIsNone(cache.get_snapshot_ceiling(prefix, b"0", database_path=database))
            self.assertEqual((b"3", 7), cache.get_snapshot_ceiling(prefix, b"0", database_path=database, dependency_databases=(dependency,)))
            cache.invalidate_snapshot_database(dependency)
            self.assertIsNone(cache.get_snapshot_ceiling(prefix, b"0", database_path=database, dependency_databases=(dependency,)))
