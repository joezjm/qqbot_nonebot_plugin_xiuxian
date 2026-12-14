"""The console reads a whole schema's columns in one query.

Importing the package connects to MySQL, so the definitions under test are
loaded from the source directly.
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2"
BACKEND = ROOT / "infrastructure/database/backend.py"
CORE = ROOT / "adapters/web/core.py"


def _load(path: Path, names: set[str], namespace: dict[str, Any]) -> dict[str, Any]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in nodes} == names, "the definitions under test were renamed"
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


class SchemaColumnRowsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.queries: list[tuple[str, tuple]] = []
        # (table, name, type, nullable, default, key, position) as information_schema returns them.
        self.rows = [
            ("back", "goods_id", "text", "YES", None, "PRI", 1),
            ("back", "user_id", "text", "NO", None, "PRI", 2),
            ("buffinfo", "id", "int", "NO", None, "PRI", 1),
            ("buffinfo", "user_id", "text", "NO", None, "", 2),
        ]

        def information_schema_rows(sql: str, params: tuple) -> list[tuple]:
            self.queries.append((sql, params))
            if "information_schema.COLUMNS" not in sql:
                return [("buffinfo",), ("back",)]
            if len(params) > 1:
                # The per-table read selects one table and has no table column.
                return [row[1:] for row in self.rows if row[0] == params[1]]
            return list(self.rows)

        self.namespace = _load(BACKEND, {"table_info", "table_infos"}, {
            "Any": Any, "schema_for": lambda database: ("game_data", True),
            "_information_schema_rows": information_schema_rows,
        })

    def test_every_table_comes_from_one_query(self) -> None:
        tables = self.namespace["table_infos"]("xiuxian.db")
        self.assertEqual(1, len(self.queries))
        self.assertNotIn("TABLE_NAME = %s", self.queries[0][0])
        self.assertEqual(("game_data",), self.queries[0][1])
        self.assertEqual({"back", "buffinfo"}, set(tables))

    def test_rows_match_the_per_table_reads(self) -> None:
        tables = self.namespace["table_infos"]("xiuxian.db")
        for table, rows in tables.items():
            per_table = self.namespace["table_info"]("xiuxian.db", table)
            self.assertEqual([tuple(row) for row in per_table], rows, table)
        # The legacy shape: (cid, name, type, notnull, default, pk).
        self.assertEqual([(0, "id", "int", 1, None, 1), (1, "user_id", "text", 1, None, 0)], tables["buffinfo"])

    def test_empty_schema_gives_no_tables(self) -> None:
        self.rows.clear()
        self.assertEqual({}, self.namespace["table_infos"]("xiuxian.db"))


class PrimaryKeyColumnsTests(unittest.TestCase):
    def test_key_order_and_legacy_semantics(self) -> None:
        pk_columns_of = _load(CORE, {"_pk_columns_of"}, {})["_pk_columns_of"]
        rows = [
            (0, "goods_id", "text", 0, None, 2),
            (1, "user_id", "text", 0, None, 1),
            (2, "name", "text", 0, None, 0),
        ]
        self.assertEqual(["user_id", "goods_id"], pk_columns_of(rows))
        self.assertEqual([], pk_columns_of([(0, "id", "int", 1, None, 0)]))
        self.assertEqual([], pk_columns_of([]))

    def test_console_functions_no_longer_read_tables_one_by_one_on_mysql(self) -> None:
        source = CORE.read_text(encoding="utf-8")
        start = source.index("def _table_infos(conn, database_path):")
        self.assertIn("return db_backend.table_infos(database_path)", source[start:start + 900])
        self.assertIn("return {name: conn.table_info(name) for name in conn.list_tables()}", source[start:start + 900])
        for name in ("get_dynamic_player_tables", "get_dynamic_trade_tables",
                     "_get_dynamic_tables", "get_database_tables"):
            body = source.index(f"def {name}(")
            following = source.find("\ndef ", body + 1)
            body = source[body:following if following != -1 else None]
            self.assertIn("_table_infos(conn, ", body, name)
            self.assertNotIn("conn.table_info(table_name)", body, name)
            self.assertNotIn("conn.get_primary_key_columns(table_name)", body, name)


if __name__ == "__main__":
    unittest.main()
