"""S2: Parse the hand-written table/column notes out of ``01~05*.md``.

Produces ``_build/docs.json``:

    {
      "tables": {"<table>": {"database": "...", "origin": "...", "purpose": "..."}},
      "columns": {"<table>": {"<column>": "<description>"}},
      "stats": {...}
    }

Only the formats that actually occur in the documents are handled:

* overview table:     ``| name | db | origin | purpose |``
* column table:       ``| col | type | constraint | description |``
* multi-column rows:  ``| group_id / gift_id | TEXT / INTEGER | 联合主键 | 群号与红包编号 |``
* inline prose:       ``- 字段：`a INTEGER`（说明）；`b TEXT`（说明）``
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DOC_ROOT = Path(
    "/Users/james23/jameszhou/workplace/github-j/xiuxian-proj/"
    "qqbot_nonebot_plugin_xiuxian/docs-bk/database-info"
)
OUT = Path(__file__).resolve().parents[1] / "_build" / "docs.json"

DB_CELLS = {
    "xiuxian.db": "game_data",
    "player.db": "player_data",
    "trade.db": "trade_data",
    "xiuxian_impart.db": "impart_data",
    "message.db": "message_data",
    "5 个库": "all",
    "5 个库均有": "all",
}

NAME_CLEAN_RE = re.compile(r"[`*\s]")
IDENT_RE = re.compile(r"^[A-Za-z_][\w]*$|^[\u4e00-\u9fa5][\w\u4e00-\u9fa5]*$")
TABLE_KEY_RE = re.compile(r"^[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)?$")


def split_row(line: str) -> list[str]:
    """Split a markdown table row into cells."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.strip() for cell in body.split("|")]


def clean_table_name(cell: str) -> str:
    """``player_rename_operations`` / ``xxx（player.db）`` → bare name."""
    text = NAME_CLEAN_RE.sub("", cell)
    text = re.sub(r"[（(][^）)]*[）)]", "", text)
    # A name is either a plain identifier or ``schema.identifier``. Anything
    # else is prose that slipped into the cell and must not become a key.
    if not TABLE_KEY_RE.match(text):
        match = re.match(r"^([A-Za-z_][\w]*|[\u4e00-\u9fa5][\w\u4e00-\u9fa5]*)", text)
        text = match.group(1) if match else ""
    return text.strip()


def parse_overview(lines: list[str]) -> dict[str, dict[str, str]]:
    """Read every ``| table | db | origin | purpose |`` row."""
    tables: dict[str, dict[str, str]] = {}
    in_overview = False
    for line in lines:
        if line.startswith("## "):
            in_overview = "概览" in line
            continue
        if not in_overview or not line.startswith("|"):
            continue
        cells = split_row(line)
        if len(cells) < 4:
            continue
        name = clean_table_name(cells[0])
        if not name or name in {"表名", "---"} or set(name) <= {"-"}:
            continue
        if name == "表名":
            continue
        database = ""
        for raw, mapped in DB_CELLS.items():
            if raw in cells[1]:
                database = mapped
                break
        tables[name] = {
            "database": database,
            "origin": cells[2].strip(),
            "purpose": cells[3].strip().rstrip("。"),
        }
    return tables


def parse_sections(lines: list[str]) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    """Read ``#### table`` sections: purpose line plus column table/prose."""
    purposes: dict[str, str] = {}
    columns: dict[str, dict[str, str]] = {}
    current: str | None = None
    in_columns = False
    heading_re = re.compile(r"^####\s+(.+)$")

    for line in lines:
        heading = heading_re.match(line)
        if heading:
            raw = heading.group(1).strip()
            name = clean_table_name(raw.split("/")[0])
            current = name if name else None
            in_columns = False
            if current:
                purposes.setdefault(current, "")
                columns.setdefault(current, {})
            continue

        if line.startswith("### ") and not heading_re.match(line):
            current = None
            continue

        if current is None:
            continue

        if line.startswith("- 用途："):
            text = line.split("：", 1)[1].strip().rstrip("。")
            if text and not purposes.get(current):
                purposes[current] = text
            continue

        if line.startswith("- 字段："):
            in_columns = True
            inline = line.split("：", 1)[1]
            for column, description in parse_inline_columns(inline):
                columns[current].setdefault(column, description)
            continue

        if line.startswith("|"):
            cells = split_row(line)
            if len(cells) < 4:
                continue
            if cells[0] in {"字段", "---"}:
                in_columns = True
                continue
            if set(cells[0]) <= {"-"}:
                continue
            if not in_columns:
                continue
            names = [n.strip() for n in cells[0].split("/")]
            description = cells[3].strip().rstrip("。")
            for name in names:
                bare = clean_table_name(name)
                if bare and IDENT_RE.match(bare):
                    columns[current].setdefault(bare, description)
            continue

        if line.startswith("- ") and not line.startswith("- 依赖"):
            # Continuation bullet inside a section; ignore.
            continue

    return purposes, columns


def parse_inline_columns(text: str) -> list[tuple[str, str]]:
    """Parse ``a INTEGER NOT NULL（说明）；b TEXT（说明）`` into pairs."""
    out: list[tuple[str, str]] = []
    for chunk in re.split(r"[；;]", text):
        piece = chunk.strip().strip("`")
        if not piece:
            continue
        match = re.match(
            r"^(?P<name>[A-Za-z_][\w]*|[\u4e00-\u9fa5][\w\u4e00-\u9fa5]*)\s+"
            r"(?P<rest>.+)$",
            piece,
        )
        if not match:
            continue
        name = match.group("name")
        rest = match.group("rest")
        note = ""
        note_match = re.search(r"[（(]([^）)]*)[）)]\s*$", rest)
        if note_match:
            note = note_match.group(1).strip()
        out.append((name, note))
    return out


def main() -> int:
    files = sorted(DOC_ROOT.glob("0[1-5]-*.md"))
    all_tables: dict[str, dict[str, str]] = {}
    all_columns: dict[str, dict[str, str]] = {}
    per_file: dict[str, Any] = {}

    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        tables = parse_overview(lines)
        purposes, columns = parse_sections(lines)

        for name, info in tables.items():
            if name not in all_tables:
                all_tables[name] = dict(info)
            else:
                # Prefer a concrete database over a repeated "all" marker.
                if all_tables[name]["database"] in {"", "all"} and info["database"]:
                    all_tables[name]["database"] = info["database"]
                if not all_tables[name]["purpose"] and info["purpose"]:
                    all_tables[name]["purpose"] = info["purpose"]

        for name, purpose in purposes.items():
            if purpose:
                all_tables.setdefault(name, {"database": "", "origin": "", "purpose": purpose})
                if not all_tables[name]["purpose"]:
                    all_tables[name]["purpose"] = purpose

        for name, cols in columns.items():
            bucket = all_columns.setdefault(name, {})
            for column, description in cols.items():
                if description and column not in bucket:
                    bucket[column] = description

        per_file[path.name] = {
            "overview_rows": len(tables),
            "sections": len(purposes),
            "columns": sum(len(v) for v in columns.values()),
        }

    payload = {
        "tables": all_tables,
        "columns": all_columns,
        "stats": {
            "files": per_file,
            "tables_with_purpose": sum(1 for v in all_tables.values() if v["purpose"]),
            "tables_with_database": sum(1 for v in all_tables.values() if v["database"]),
            "total_tables": len(all_tables),
            "tables_with_columns": len(all_columns),
            "total_columns": sum(len(v) for v in all_columns.values()),
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["stats"], ensure_ascii=False, indent=2))
    print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
