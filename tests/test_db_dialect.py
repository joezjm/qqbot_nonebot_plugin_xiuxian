"""Dialect contract tests for the SQLite -> MySQL migration (P0).

The dialect layer must be loadable both as a package module and as a bare
source file, because ``backend.py`` keeps supporting source-file loading.
These tests therefore load ``dialect.py`` directly by path.
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
DIALECT_PATH = PACKAGE_ROOT / "infrastructure" / "database" / "dialect.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dialect = _load("xiuxian_db_dialect", DIALECT_PATH)


class DialectResolutionTests(unittest.TestCase):
    def test_default_dialect_is_sqlite(self) -> None:
        self.assertIsInstance(dialect.get_dialect(), dialect.SQLiteDialect)
        self.assertEqual(dialect.get_dialect().name, "sqlite")

    def test_lookup_by_name(self) -> None:
        self.assertEqual(dialect.get_dialect("sqlite").name, "sqlite")
        self.assertEqual(dialect.get_dialect("mysql").name, "mysql")

    def test_lookup_is_case_insensitive(self) -> None:
        self.assertEqual(dialect.get_dialect("MySQL").name, "mysql")

    def test_unknown_dialect_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            dialect.get_dialect("postgres")

    def test_available_names_are_stable(self) -> None:
        self.assertEqual(dialect.available_dialects(), ("sqlite", "mysql"))


class IdentifierQuotingTests(unittest.TestCase):
    def test_sqlite_quotes_with_double_quotes(self) -> None:
        self.assertEqual(dialect.SQLiteDialect().quote_ident("back"), '"back"')

    def test_sqlite_doubles_embedded_quotes(self) -> None:
        self.assertEqual(dialect.SQLiteDialect().quote_ident('a"b'), '"a""b"')

    def test_mysql_quotes_with_backticks(self) -> None:
        self.assertEqual(dialect.MySQLDialect().quote_ident("back"), "`back`")

    def test_mysql_doubles_embedded_backticks(self) -> None:
        self.assertEqual(dialect.MySQLDialect().quote_ident("a`b"), "`a``b`")

    def test_sqlite_ignores_schema_prefix(self) -> None:
        self.assertEqual(dialect.SQLiteDialect().qualify_ident("player_data", "boss"), '"boss"')

    def test_mysql_qualifies_with_schema(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().qualify_ident("player_data", "boss"),
            "`player_data`.`boss`",
        )


class PlaceholderConversionTests(unittest.TestCase):
    """Both dialects bind qmark parameters.

    MySQL keeps ``?`` because the codebase already writes 8,884 qmark
    placeholders in the unit-of-work layer, and a qmark driver keeps literal
    ``%`` (``LIKE '%x%'``, ``DATE_FORMAT('%Y')``) free of driver-level ``%%``
    escaping.  Only the PostgreSQL-shaped ``%s`` at the compatibility
    boundary is rewritten.
    """

    def test_sqlite_rewrites_percent_s_to_qmark(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SELECT * FROM t WHERE id = %s"),
            "SELECT * FROM t WHERE id = ?",
        )

    def test_mysql_rewrites_percent_s_to_qmark(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT * FROM t WHERE id = %s"),
            "SELECT * FROM t WHERE id = ?",
        )

    def test_mysql_keeps_existing_qmark(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT * FROM t WHERE id = ?"),
            "SELECT * FROM t WHERE id = ?",
        )

    def test_mysql_keeps_literal_percent_unescaped(self) -> None:
        sql = "SELECT * FROM t WHERE name LIKE 'a%' AND d = DATE_FORMAT(x,'%Y') AND id = %s"
        self.assertEqual(
            dialect.MySQLDialect().convert_sql(sql),
            "SELECT * FROM t WHERE name LIKE 'a%' AND d = DATE_FORMAT(x,'%Y') AND id = ?",
        )

    def test_mysql_leaves_string_literals_untouched(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT '?' , %s FROM t"),
            "SELECT '?' , ? FROM t",
        )

    def test_mysql_leaves_quoted_identifiers_untouched(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql('SELECT "?" , %s FROM t'),
            'SELECT "?" , ? FROM t',
        )

    def test_mysql_leaves_line_comments_untouched(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT 1 -- %s here\n, %s"),
            "SELECT 1 -- %s here\n, ?",
        )

    def test_mysql_leaves_block_comments_untouched(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT /* %s */ %s"),
            "SELECT /* %s */ ?",
        )


class SqliteCompatibilityRewriteTests(unittest.TestCase):
    """SQLite keeps the legacy PostgreSQL-shaped input rewrites verbatim."""

    def test_btrim_becomes_trim(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SELECT btrim(name) FROM t"),
            "SELECT trim(name) FROM t",
        )

    def test_ilike_becomes_like(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SELECT * FROM t WHERE a ILIKE %s"),
            "SELECT * FROM t WHERE a LIKE ?",
        )

    def test_nulls_last_is_dropped(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SELECT * FROM t ORDER BY a NULLS LAST"),
            "SELECT * FROM t ORDER BY a",
        )

    def test_for_update_skip_locked_is_dropped(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SELECT * FROM t FOR UPDATE SKIP LOCKED"),
            "SELECT * FROM t",
        )

    def test_set_local_becomes_noop_query(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().convert_sql("SET LOCAL search_path TO x"),
            "SELECT 1",
        )


class MysqlNativeSyntaxTests(unittest.TestCase):
    def test_mysql_keeps_for_update_skip_locked(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SELECT * FROM t FOR UPDATE SKIP LOCKED"),
            "SELECT * FROM t FOR UPDATE SKIP LOCKED",
        )

    def test_mysql_therefore_needs_no_set_local_rewrite(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().convert_sql("SET SESSION time_zone = '+08:00'"),
            "SET SESSION time_zone = '+08:00'",
        )


class DateExpressionTests(unittest.TestCase):
    def test_sqlite_uses_substr_cast(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().date_expression("created_at"),
            "substr(CAST(created_at AS TEXT), 1, 10)",
        )

    def test_mysql_uses_date_cast(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().date_expression("created_at"),
            "DATE(created_at)",
        )

    def test_mysql_now_expression_has_microseconds(self) -> None:
        self.assertEqual(dialect.MySQLDialect().now_expression(), "NOW(6)")

    def test_sqlite_now_expression(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().now_expression(),
            "strftime('%Y-%m-%d %H:%M:%f','now')",
        )


class TransactionStatementTests(unittest.TestCase):
    def test_sqlite_plain_begin(self) -> None:
        self.assertEqual(dialect.SQLiteDialect().begin_statement(immediate=False), "BEGIN")

    def test_sqlite_immediate_begin(self) -> None:
        self.assertEqual(
            dialect.SQLiteDialect().begin_statement(immediate=True), "BEGIN IMMEDIATE"
        )

    def test_mysql_plain_begin(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().begin_statement(immediate=False), "START TRANSACTION"
        )

    def test_mysql_immediate_reads_as_serializable(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().begin_statement(immediate=True),
            "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE",
        )


class MetadataQueryTests(unittest.TestCase):
    def test_sqlite_table_query_uses_sqlite_master(self) -> None:
        sql, params = dialect.SQLiteDialect().table_names_query()
        self.assertIn("sqlite_master", sql)
        self.assertEqual(params, ())

    def test_mysql_table_query_uses_information_schema(self) -> None:
        sql, params = dialect.MySQLDialect().table_names_query()
        self.assertIn("information_schema.TABLES", sql)
        self.assertIn("TABLE_SCHEMA = DATABASE()", sql)
        self.assertIn("BASE TABLE", sql)
        self.assertEqual(params, ())

    def test_sqlite_column_query_uses_pragma(self) -> None:
        sql, params = dialect.SQLiteDialect().column_names_query("back")
        self.assertEqual(sql, 'PRAGMA table_info("back")')
        self.assertEqual(params, ())

    def test_sqlite_column_query_escapes_identifier(self) -> None:
        sql, _ = dialect.SQLiteDialect().column_names_query('a"b')
        self.assertEqual(sql, 'PRAGMA table_info("a""b")')

    def test_mysql_column_query_uses_information_schema(self) -> None:
        sql, params = dialect.MySQLDialect().column_names_query("back")
        self.assertIn("information_schema.COLUMNS", sql)
        self.assertIn("COLUMN_NAME", sql)
        self.assertEqual(params, ("back",))

    def test_mysql_primary_key_query_uses_key_column_usage(self) -> None:
        sql, params = dialect.MySQLDialect().primary_key_query("back")
        self.assertIn("KEY_COLUMN_USAGE", sql)
        self.assertIn("PRIMARY", sql)
        self.assertEqual(params, ("back",))


class ParameterBindingTests(unittest.TestCase):
    def test_sqlite_binding_is_unchanged(self) -> None:
        self.assertEqual(dialect.SQLiteDialect().adapt_param(7), 7)

    def test_mysql_binding_rejects_overflow_instead_of_stringifying(self) -> None:
        huge = 10 ** 66
        with self.assertRaises(ValueError):
            dialect.MySQLDialect().adapt_param(huge)

    def test_mysql_binding_accepts_int64_bounds(self) -> None:
        self.assertEqual(
            dialect.MySQLDialect().adapt_param(2 ** 63 - 1), 2 ** 63 - 1
        )
        self.assertEqual(
            dialect.MySQLDialect().adapt_param(-(2 ** 63)), -(2 ** 63)
        )

    def test_mysql_binding_accepts_decimal_upper_bound(self) -> None:
        self.assertEqual(dialect.MySQLDialect().adapt_param(10 ** 65 - 1), 10 ** 65 - 1)


class NoBehaviorDriftTests(unittest.TestCase):
    """The refactor must not change what SQLite actually executes."""

    CASES = (
        "SELECT %s",
        "SELECT * FROM t WHERE a = %s AND b = '%s'",
        "SELECT btrim(x) ILIKE %s NULLS LAST FOR UPDATE SKIP LOCKED",
        "SET LOCAL x TO y",
        "SELECT strftime('%s', c) FROM t WHERE id = %s",
        "SELECT 'it''s %s', \"a\"\"%s\", %s",
        "INSERT INTO t(a) VALUES (%s) ON CONFLICT(a) DO UPDATE SET a=%s",
        "",
        None,
    )

    def test_matches_backend_convert_sql(self) -> None:
        backend = _load(
            "xiuxian_db_backend_for_drift",
            PACKAGE_ROOT / "infrastructure" / "database" / "backend.py",
        )
        sqlite = dialect.SQLiteDialect()
        for sql in self.CASES:
            with self.subTest(sql=sql):
                self.assertEqual(sqlite.convert_sql(sql), backend._convert_sql(sql))

    def test_matches_backend_quote_ident(self) -> None:
        backend = _load(
            "xiuxian_db_backend_for_quote",
            PACKAGE_ROOT / "infrastructure" / "database" / "backend.py",
        )
        sqlite = dialect.SQLiteDialect()
        for name in ("back", 'a"b', "user_xiuxian", ""):
            with self.subTest(name=name):
                self.assertEqual(sqlite.quote_ident(name), backend.quote_ident(name))

    def test_matches_backend_date_expression(self) -> None:
        backend = _load(
            "xiuxian_db_backend_for_date",
            PACKAGE_ROOT / "infrastructure" / "database" / "backend.py",
        )
        sqlite = dialect.SQLiteDialect()
        for value in ("created_at", "t.x"):
            with self.subTest(value=value):
                self.assertEqual(
                    sqlite.date_expression(value), backend.date_expression(value)
                )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
