"""S2b: Extract the config-driven column lists for the five legacy core tables.

``user_xiuxian`` / ``user_cd`` / ``sects`` / ``back`` / ``BuffInfo`` are created
from ``CREATE TABLE`` with a handful of columns, then topped up at runtime by

    for i in XiuConfig().sql_user_xiuxian:
        ALTER TABLE user_xiuxian ADD COLUMN {i} {column_def}

where ``column_def`` comes from ``_compat_column_definition``: a text column set
decides between ``TEXT DEFAULT NULL`` and ``INTEGER DEFAULT 0``.

Both inputs are literals in the source, so the final shape is statically known.
Without this step the five most important tables come out truncated.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

PACKAGE_ROOT = Path(
    "/Users/james23/jameszhou/workplace/github-j/xiuxian-proj/"
    "qqbot_nonebot_plugin_xiuxian/nonebot_plugin_xiuxian_2"
)
CONFIG_PATH = PACKAGE_ROOT / "infrastructure" / "config" / "main.py"
STORAGE_PATH = PACKAGE_ROOT / "infrastructure" / "database" / "game_storage.py"
OUT = Path(__file__).resolve().parents[1] / "_build" / "config_columns.json"

# ``sql_<x>`` attribute → table name. The source spells the buff table
# ``buffinfo`` (lowercase) in ``CREATE TABLE``; keep it identical so the join
# in ``convert.py`` does not depend on case.
ATTR_TO_TABLE = {
    "sql_user_xiuxian": "user_xiuxian",
    "sql_user_cd": "user_cd",
    "sql_sects": "sects",
    "sql_back": "back",
    "sql_buff": "buffinfo",
}

TEXT_SET_TO_TABLE = {
    "_USER_CD_TEXT_COLUMNS": "user_cd",
    "_BACK_TEXT_COLUMNS": "back",
    "_USER_XIUXIAN_TEXT_COLUMNS": "user_xiuxian",
}


def _literal_list(node: ast.AST) -> list[str] | None:
    try:
        value = ast.literal_eval(node)
    except Exception:  # noqa: BLE001
        return None
    if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
        return list(value)
    return None


def parse_config_columns() -> dict[str, list[str]]:
    tree = ast.parse(CONFIG_PATH.read_text(encoding="utf-8", errors="replace"))
    result: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        # ``self.sql_user_xiuxian = [...]``
        if not isinstance(target, ast.Attribute):
            continue
        table = ATTR_TO_TABLE.get(target.attr)
        if not table:
            continue
        columns = _literal_list(node.value)
        if columns:
            result[table] = columns
    return result


def parse_text_columns() -> dict[str, set[str]]:
    tree = ast.parse(STORAGE_PATH.read_text(encoding="utf-8", errors="replace"))
    result: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        table = TEXT_SET_TO_TABLE.get(target.id)
        if not table:
            continue
        try:
            value = ast.literal_eval(node.value)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(value, (set, frozenset, list, tuple)):
            result[table] = {str(v) for v in value}
    return result


def main() -> int:
    columns = parse_config_columns()
    text_columns = parse_text_columns()

    payload: dict[str, Any] = {"tables": {}, "stats": {}}
    for table, names in columns.items():
        text_set = text_columns.get(table, set())
        payload["tables"][table] = [
            {
                "name": name,
                "definition": "TEXT DEFAULT NULL" if name in text_set else "INTEGER DEFAULT 0",
            }
            for name in names
        ]

    payload["stats"] = {
        "tables": len(payload["tables"]),
        "columns": sum(len(v) for v in payload["tables"].values()),
        "text_sets_found": sorted(text_columns),
        "missing": sorted(set(ATTR_TO_TABLE.values()) - set(payload["tables"])),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["stats"], ensure_ascii=False, indent=2))
    print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
