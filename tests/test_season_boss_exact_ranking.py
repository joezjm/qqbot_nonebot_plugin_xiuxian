"""Exact range indexes remove population UDF work without caching live ranks."""
from datetime import date
from contextlib import nullcontext
from pathlib import Path
import json
from tests import mysql_client
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, sqlite_int_compare, sqlite_int_sort_key
from nonebot_plugin_xiuxian_2.features.base.indexed_ranking import (
    BOSS_INTEGRAL_ORDER_INDEX, BOSS_INTEGRAL_RANK_INDEX,
    SEASON_SCORE_ORDER_INDEX, SEASON_SCORE_RANK_INDEX, rank_index_available,
)
from nonebot_plugin_xiuxian_2.features.boss.integral_repository import BossIntegralSqlRepository
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_exact_rank_indexes
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, message_store
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.base import season_rank_service as season
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from tests.test_db_backend import db_backend
from tests.test_grouped_ranking_read_stage import _legacy


class SeasonBossExactRankingTests(unittest.TestCase):
    now = date(2026, 11, 28)

    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.game, self.player = (Path(temporary.name) / name for name in ("game.db", "player.db"))
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute("DROP TABLE season_rank")
            message_store.apply_season_rank_exact_indexes(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_boss_exact_rank_indexes(uow)
        self.connection = db_backend.connect(self.game)
        self.addCleanup(self.connection.close)
        self.statements = []
        self.manager = SimpleNamespace(conn=self.connection, database_path=self.game,
                                       lock=threading.RLock(), _read_query=self.read,
                                       _repository_read_connection=lambda: nullcontext(self.connection))
        active = patch.object(season, "_sql_message", return_value=self.manager)
        active.start()
        self.addCleanup(active.stop)
        self.boss = BossIntegralSqlRepository(self.player)

    def read(self, sql, params=(), *, dict_row=False, one=False):
        self.statements.append((sql, params))
        cursor = self.connection.execute(sql, params)
        columns = [column[0] for column in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return (rows[0] if rows else None) if one else rows

    def seed(self):
        values = [str(10**80 + 1).encode(), str(10**80 + 1), str(10**80 + 2),
                  "1e3", "19.9", 19.9, 0, "-4", "bad", None, b"\xff", "NaN", "Infinity"]
        keys = []
        with DatabaseUnitOfWork(self.game) as uow:
            nullable_score = not next(row["notnull"] for row in uow.query_all("PRAGMA table_info(season_rank)")
                                      if row["name"] == "score")
            for mode in season.SEASON_RANK_MODES:
                for kind in season.DEFAULT_SEASON_RANK_TYPES:
                    key, normalized, period = season._build_rank_identity(kind, mode, self.now)
                    keys.append(key)
                    # Raw score affinity is intentionally absent in this legacy shape.
                    for index, value in enumerate(values):
                        uow.execute("INSERT INTO season_rank VALUES(?,?,?,?,?,0,?,'{}','a')",
                                    (key, normalized, period, kind, str(index),
                                     value if value is not None or nullable_score else 0))
        with DatabaseUnitOfWork(self.player) as uow:
            for index, value in enumerate(values):
                # NULL is represented as zero by the standard NOT NULL boss schema.
                uow.execute("INSERT INTO boss_limit(user_id,integral) VALUES(?,?)", (str(index), value if value is not None else 0))
        return keys

    def legacy_season(self, actor, key):
        row = self.read(
            "SELECT r.*,COALESCE(u.user_name,r.user_id) AS user_name FROM season_rank r "
            "LEFT JOIN user_xiuxian u ON u.user_id=r.user_id AND r.user_id<>'' "
            "WHERE r.rank_key=? AND r.user_id=? ORDER BY xiuxian_int_text(r.score) "
            "COLLATE xiuxian_integer DESC,r.updated_at ASC LIMIT 1", (key, actor), one=True)
        if row is None:
            return None
        row["rank"] = self.read("SELECT COUNT(*)+1 AS n FROM season_rank WHERE rank_key=? "
                                "AND xiuxian_int_cmp(score,?)>0", (key, as_int_like(row["score"])), one=True)["n"]
        row["score"] = as_int_like(row["score"])
        # Independent of the product hydrator: stored extra JSON; empty/malformed -> {}.
        try:
            parsed = json.loads(row["extra"]) if row["extra"] else {}
        except (TypeError, ValueError):
            parsed = {}
        row["extra_data"] = parsed
        return row


    def test_index_updates_rollback_and_stale_public_snapshots_keep_personal_values_live(self):
        keys = self.seed()
        old_top = season.get_top_season_rank("战力", "weekly", now=self.now)
        boss_top, old_boss_rank = self.boss.top_integrals_snapshot_with_rank(50, "0")
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("UPDATE season_rank SET score=? WHERE user_id='0'", (str(10**81).encode(),))
        self.assertEqual(1, season.get_user_current_season_entries("0", now=self.now)[0]["rank"])
        self.assertEqual(old_top, season.get_top_season_rank("战力", "weekly", now=self.now))
        result = self.boss.grant_integral("0", 10**81)
        self.assertTrue(result.succeeded)
        same_top, fresh_rank = self.boss.top_integrals_snapshot_with_rank(50, "0")
        self.assertEqual(boss_top, same_top)
        self.assertEqual(1, fresh_rank.rank)
        self.assertEqual(old_boss_rank.value + 10**81, fresh_rank.value)
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            with DatabaseUnitOfWork(self.game) as uow:
                uow.execute("UPDATE season_rank SET score=-1 WHERE user_id='0'")
                raise RuntimeError("rollback")
        self.assertEqual(self.legacy_season("0", keys[0]),
                         season.get_user_season_rank("0", "交易活跃", "weekly", now=self.now))


    def test_boss_legacy_duplicate_identity_and_wrong_index_use_existing_fallback(self):
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute("DROP TABLE season_rank")
            uow.executemany("INSERT INTO boss_limit(user_id,integral) VALUES(?,?)", (("Ab", 7), ("ab", 100), ("x", 8)))
            apply_boss_exact_rank_indexes(uow)
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            for actor in ("ab", "x"):
                top, rank = _legacy(uow, "boss_limit", "integral", actor)
                self.assertEqual(rank, self.boss._integral_rank_in_uow(uow, actor))
                self.assertEqual([(str(row["user_id"]), as_int_like(row["value"])) for row in top],
                                 self.boss._top_integrals_in_uow(uow, 50))
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute(f'CREATE INDEX "{SEASON_SCORE_RANK_INDEX.name}" ON season_rank(score)')
            self.assertFalse(rank_index_available(uow, self.game, SEASON_SCORE_RANK_INDEX))

    def test_personal_season_preserves_primary_key_ties_across_sects_and_name_duplicates(self):
        keys = self.seed()
        with DatabaseUnitOfWork(self.game) as uow:
            # Insert in reverse sect order so rowid order cannot pass this check.
            uow.executemany("INSERT INTO season_rank SELECT rank_key,mode,period_key,rank_type,"
                            "user_id,?,score,?,updated_at FROM season_rank WHERE user_id='0' AND sect_id=0",
                            ((9, '{"tie":9}'), (-2, '{"tie":-2}')))
            uow.executemany("INSERT INTO user_xiuxian VALUES('0',?)", (("first",), ("second",)))
        expected = [self.legacy_season("0", key) for key in keys]
        actual = season.get_user_current_season_entries("0", now=self.now)
        self.assertEqual(expected, actual)
        self.assertTrue(all(row["sect_id"] == -2 for row in actual))

    def test_season_proof_and_query_use_the_borrowed_reader_not_the_managers_writer(self):
        keys = self.seed()
        other = db_backend.connect(self.game.with_name("other.db"))
        self.addCleanup(other.close)
        self.manager.conn = other
        # Table readiness has its own writer/schema contract. This check isolates
        # the subsequent ranking read stage and its index proof.
        with patch.object(season, "ensure_season_rank_table", return_value=True), \
                patch.object(season, "rank_index_available", wraps=rank_index_available) as proof, \
                patch.object(self.manager, "_read_query", side_effect=AssertionError("different reader")):
            self.assertEqual(self.legacy_season("0", keys[0]),
                             season.get_user_season_rank("0", "交易活跃", "weekly", now=self.now))
            self.assertIs(proof.call_args.args[0], self.connection)

    def test_nonstandard_season_migration_does_not_change_legacy_tie_traversal(self):
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute("SELECT 1"
)
            message_store.apply_season_rank_exact_indexes(uow)
            indexes = {row["name"] for row in uow.query_all("PRAGMA index_list(season_rank)")}
            self.assertNotIn(SEASON_SCORE_ORDER_INDEX.name, indexes)
            self.assertNotIn(SEASON_SCORE_RANK_INDEX.name, indexes)
        self.seed()
        key = season._build_rank_identity("战力", "weekly", self.now)[0]
        self.assertEqual(self.legacy_season("0", key),
                         season.get_user_season_rank("0", "战力", "weekly", now=self.now))

    def test_new_migrations_skip_existing_incomplete_legacy_tables(self):
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute("SELECT 1"
)
            message_store.apply_season_rank_exact_indexes(uow)
            self.assertFalse(rank_index_available(uow, self.game, SEASON_SCORE_RANK_INDEX))
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("DROP TABLE season_rank")
            uow.execute("DROP TABLE season_rank")
            apply_boss_exact_rank_indexes(uow)
            self.assertFalse(rank_index_available(uow, self.player, BOSS_INTEGRAL_RANK_INDEX))

    def test_collated_season_schema_keeps_legacy_key_matching_even_with_new_indexes(self):
        for collation, change in (("NOCASE", str.upper), ("RTRIM", lambda key: key + "  ")):
            with self.subTest(collation=collation):
                with DatabaseUnitOfWork(self.game) as uow:
                    uow.execute("DROP TABLE season_rank")
                    uow.execute("SELECT 1"

)
                    message_store.apply_season_rank_exact_indexes(uow)
                    key, mode, period = season._build_rank_identity("战力", "weekly", self.now)
                    for actor, value in (("one", -1), ("two", None), ("three", 1)):
                        uow.execute("INSERT INTO season_rank VALUES(?,?,?,?,?,0,?,'{}','a')",
                                    (change(key), mode, period, "战力", actor, value))
                    self.assertFalse(rank_index_available(uow, self.game, SEASON_SCORE_RANK_INDEX))
                self.assertEqual(self.legacy_season("one", key),
                                 season.get_user_season_rank("one", "战力", "weekly", now=self.now))


if __name__ == "__main__":
    unittest.main()
