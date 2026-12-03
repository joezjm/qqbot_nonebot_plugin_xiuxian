from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


BASE = Path(__file__).resolve().parent
ASSETS = {
    ("game", "user_xiuxian"): {"stone", "exp", "power", "hp", "mp", "atk"},
    ("game", "stone_gift_limits"): {"sent_amount", "received_amount"},
    ("game", "stone_gift_operations"): {"gross_amount", "net_amount", "fee_amount"},
    ("game", "stone_training_operations"): {"exp_gain", "stone_cost"},
    ("game", "season_rank"): {"score"},
    ("game", "back"): {"goods_num", "bind_num"},
    ("impart", "xiuxian_impart"): {"stone_num"},
}
TEXT_OVERRIDES = {("game", "user_xiuxian"): {"create_time", "level_up_cd"}}
SKIP_INDEXES = {
    "training_points_rank_idx",
    "training_completed_rank_idx",
    "idx_user_xiuxian_user_id_numeric_v1",
}


def quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def identifier(value: str) -> str:
    if len(value.encode()) <= 63:
        return value
    return value[:40] + "_" + hashlib.sha256(value.encode()).hexdigest()[:16]


def closing_parenthesis(sql: str, start: int) -> int:
    assert sql[start] == "("
    depth, quoted, i = 0, None, start
    while i < len(sql):
        char = sql[i]
        if quoted:
            if char == quoted:
                if i + 1 < len(sql) and sql[i + 1] == quoted:
                    i += 2
                    continue
                quoted = None
        elif char in ("'", '"'):
            quoted = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("Unbalanced metadata SQL")


def check_expressions(sql: str) -> list[str]:
    result, offset = [], 0
    while match := re.search(r"\bCHECK\s*\(", sql[offset:], re.I):
        start = offset + match.end() - 1
        end = closing_parenthesis(sql, start)
        result.append(sql[start + 1:end])
        offset = end + 1
    return result


def split_keys(sql: str) -> list[str]:
    result, depth, quoted, start, i = [], 0, None, 0, 0
    while i < len(sql):
        char = sql[i]
        if quoted:
            if char == quoted:
                if i + 1 < len(sql) and sql[i + 1] == quoted:
                    i += 2
                    continue
                quoted = None
        elif char in ("'", '"'):
            quoted = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            result.append(sql[start:i].strip())
            start = i + 1
        i += 1
    result.append(sql[start:].strip())
    return result


def index_body(sql: str) -> tuple[str, str]:
    match = re.search(r'\bON\s+(?:"[^"]+"|[a-zA-Z_][a-zA-Z0-9_]*)\s*\(', sql, re.I)
    if not match:
        raise ValueError("Unsupported index SQL: " + sql)
    start = match.end() - 1
    end = closing_parenthesis(sql, start)
    body, tail = sql[start + 1:end], sql[end + 1:].strip().rstrip(";")
    for function in ("xiuxian_int_sort_key_compact", "xiuxian_int_sort_key", "xiuxian_int_text"):
        while match := re.search(r"\b" + function + r"\s*\(", body):
            start = match.end() - 1
            end = closing_parenthesis(body, start)
            body = body[:match.start()] + "(" + body[start + 1:end] + ")" + body[end + 1:]
    while match := re.search(r"\bxiuxian_int_cmp\s*\(", body):
        start = match.end() - 1
        end = closing_parenthesis(body, start)
        args = split_keys(body[start + 1:end])
        predicate = re.match(r"\s+IS\s+NOT\s+NULL", body[end + 1:], re.I)
        if len(args) != 2 or predicate is None:
            raise ValueError("Unsupported numeric index predicate")
        body = body[:match.start()] + "(" + args[0] + " IS NOT NULL)" + body[end + 1 + predicate.end():]
    body = re.sub(r"\s+COLLATE\s+xiuxian_integer", "", body, flags=re.I)
    tail = re.sub(r"json_extract\(state_json,\s*'\$\.phase'\)", "(state_json::json ->> 'phase')", tail)
    if "xiuxian_int_" in body or "json_extract" in tail:
        raise ValueError("Unconverted index SQL")
    return body, tail


def main(*, overwrite: bool = False) -> None:
    target = BASE / "postgresql_schema_draft.sql"
    report = BASE / "postgresql_conversion_notes.json"
    if not overwrite and (target.exists() or report.exists()):
        raise FileExistsError("Refusing to overwrite existing output files")
    inventory = json.loads((BASE / "schema_inventory.json").read_text())
    lines = [
        "-- PostgreSQL 17 STRUCTURE REVIEW DRAFT, 2026-11-30, from SQLite metadata only.",
        "-- 535 existing tables. No player rows exported. NOT verified by a PostgreSQL server.",
        "-- NOT a production migration. Only use in an EMPTY ISOLATED target after review.",
        "-- Generic INTEGER/INT maps to NUMERIC: SQLite affinity can contain fractional values.",
        "-- Explicit asset fields use exact_integer; complete field contracts before import.",
        "-- Source-only tables, runtime-control tables and runtime numeric UDFs are not included.",
        "-- Preserve rowid, precision states, payload/hash, sequence and source history separately.",
        "-- Review nullable legacy PKs, ASCII NOCASE, skipped indexes and all data conversion.",
        "BEGIN;",
        "CREATE SCHEMA IF NOT EXISTS compat;",
    ]
    for owner in ("game", "player", "trade", "impart", "message"):
        lines.append("CREATE SCHEMA IF NOT EXISTS " + quote(owner) + ";")
    lines.extend([
        "CREATE DOMAIN compat.exact_integer AS NUMERIC",
        "  CHECK (VALUE = trunc(VALUE) AND VALUE <> 'NaN'::numeric AND VALUE <> 'Infinity'::numeric AND VALUE <> '-Infinity'::numeric);",
        "CREATE FUNCTION compat.json_valid(value TEXT) RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE STRICT AS $fn$",
        "BEGIN PERFORM value::json; RETURN TRUE; EXCEPTION WHEN data_exception THEN RETURN FALSE; END; $fn$;",
        "CREATE FUNCTION compat.sqlite_nocase(value TEXT) RETURNS TEXT LANGUAGE sql IMMUTABLE STRICT AS $fn$",
        "SELECT translate(value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'); $fn$;",
        "",
    ])
    notes = {"scope": "Structure draft, no row profiling or PostgreSQL execution", "tables": [], "skipped_indexes": []}
    foreign_keys, nocase = [], []
    counters = {"source_tables": 0, "source_columns": 0, "rowid_alias_tables": 0, "added_rowid_tables": 0,
                "exact_asset_columns": 0, "checks": 0, "implicit_unique_constraints": 0,
                "explicit_indexes": 0, "extra_nocase_indexes": 0, "foreign_keys": 0, "triggers": 4}
    for database in inventory["databases"]:
        owner = database["owner"]
        if owner not in {"game", "player", "trade", "impart", "message"}:
            raise ValueError("Unknown owner")
        for table in database["tables"]:
            name, columns = table["name"], table["columns"]
            pk = sorted((column for column in columns if column["pk"]), key=lambda column: column["pk"])
            alias = pk[0]["name"] if len(pk) == 1 and pk[0]["type"].upper() == "INTEGER" and "WITHOUT ROWID" not in table["sql"].upper() else None
            row = {"owner": owner, "table": name, "rowid_alias": alias, "added_rowid": alias is None,
                   "nullable_pk": [column["name"] for column in pk if not column["notnull"] and column["name"] != alias],
                   "exact_fields": [], "text_overrides": [], "checks": check_expressions(table["sql"])}
            definitions = []
            for column in columns:
                if column["hidden"]:
                    raise ValueError("Generated/hidden columns require explicit review")
                if column["name"] == alias:
                    mapped = "BIGINT GENERATED BY DEFAULT AS IDENTITY"
                elif column["name"] in ASSETS.get((owner, name), set()):
                    mapped = "compat.exact_integer"
                    row["exact_fields"].append(column["name"])
                elif column["name"] in TEXT_OVERRIDES.get((owner, name), set()):
                    mapped = "TEXT"
                    row["text_overrides"].append(column["name"])
                else:
                    mapped = {"INTEGER": "NUMERIC", "INT": "NUMERIC", "NUMERIC": "NUMERIC", "TEXT": "TEXT",
                              "REAL": "DOUBLE PRECISION", "TIMESTAMP": "TIMESTAMP WITHOUT TIME ZONE"}[column["type"].upper()]
                definition = quote(column["name"]) + " " + mapped
                if mapped == "TEXT":
                    definition += ' COLLATE "C"'
                if column["notnull"]:
                    definition += " NOT NULL"
                default = column["dflt_value"]
                if default is not None and column["name"] != alias:
                    if str(default).upper() == "CURRENT_TIMESTAMP":
                        default = "to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')" if mapped == "TEXT" else "(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')"
                    definition += " DEFAULT " + str(default)
                definitions.append(definition)
            if pk:
                definitions.append("PRIMARY KEY (" + ", ".join(quote(column["name"]) for column in pk) + ")")
            if alias is None:
                if any(column["name"] == "__sqlite_rowid" for column in columns):
                    raise ValueError("Reserved rowid column collision")
                definitions.append('"__sqlite_rowid" BIGINT GENERATED BY DEFAULT AS IDENTITY UNIQUE')
            for expression in row["checks"]:
                definitions.append("CHECK (" + re.sub(r"\bjson_valid\s*\(", "compat.json_valid(", expression) + ")")
            for index in table["indexes"]:
                if index["origin"] == "u":
                    keys = [column for column in index["columns"] if column["key"]]
                    if any(column["cid"] < 0 for column in keys):
                        raise ValueError("Unsupported implicit unique expression")
                    definitions.append("UNIQUE (" + ", ".join(quote(column["name"]) for column in keys) + ")")
                    counters["implicit_unique_constraints"] += 1
            lines.extend(["-- SOURCE " + database["source_file"] + " TABLE " + name,
                          "-- ROWID " + (alias or "__sqlite_rowid; extra metadata column must be hidden from legacy SELECT * results")])
            if row["nullable_pk"]:
                lines.append("-- REVIEW nullable SQLite PK: " + ", ".join(row["nullable_pk"]) + "; PostgreSQL PK rejects NULL.")
            lines.extend(["CREATE TABLE " + quote(owner) + "." + quote(name) + " (",
                          "  " + ",\n  ".join(definitions), ");", ""])
            notes["tables"].append(row)
            counters["source_tables"] += 1
            counters["source_columns"] += len(columns)
            counters["rowid_alias_tables"] += int(alias is not None)
            counters["added_rowid_tables"] += int(alias is None)
            counters["exact_asset_columns"] += len(row["exact_fields"])
            counters["checks"] += len(row["checks"])
            foreign_keys.extend((owner, name, foreign_key) for foreign_key in table["foreign_keys"])
            if "COLLATE NOCASE" in table["sql"].upper():
                if (owner, name) != ("game", "xianshi_watchlist"):
                    raise ValueError("Unreviewed NOCASE table")
                nocase.append((owner, name))
    lines.append("-- EXPLICIT INDEXES: integer ranking semantics require data/field review.")
    for database in inventory["databases"]:
        owner = database["owner"]
        for table in database["tables"]:
            for index in table["indexes"]:
                if not index["sql"]:
                    continue
                if index["name"] in SKIP_INDEXES:
                    notes["skipped_indexes"].append({"owner": owner, "table": table["name"], "name": index["name"],
                                                     "reason": "SQLite CAST overflow/fraction/non-numeric-ID semantics require review", "sql": index["sql"]})
                    lines.append("-- REVIEW SKIPPED INDEX " + owner + "." + index["name"])
                    continue
                body, tail = index_body(index["sql"])
                keys = []
                if all(column["cid"] >= 0 for column in index["columns"] if column["key"]):
                    keys = [quote(column["name"]) + (" DESC NULLS LAST" if column["desc"] else " ASC NULLS FIRST")
                            for column in index["columns"] if column["key"]]
                else:
                    for key in split_keys(body):
                        direction = re.search(r"\s+(ASC|DESC)$", key, re.I)
                        order = direction.group(1).upper() if direction else "ASC"
                        expression = key[:direction.start()].strip() if direction else key.strip()
                        keys.append("(" + expression + ") " + order + (" NULLS LAST" if order == "DESC" else " NULLS FIRST"))
                lines.append("CREATE " + ("UNIQUE " if index["unique"] else "") + "INDEX " + quote(identifier(index["name"]))
                             + " ON " + quote(owner) + "." + quote(table["name"]) + " (" + ", ".join(keys) + ")"
                             + (" " + tail if tail else "") + ";")
                counters["explicit_indexes"] += 1
    for owner, name in nocase:
        lines.extend(["-- REVIEW: ASCII NOCASE; lookups and ON CONFLICT must match this expression.",
                      "CREATE UNIQUE INDEX xianshi_watchlist_sqlite_nocase ON game.xianshi_watchlist(user_id, compat.sqlite_nocase(goods_name));"])
    lines.append("-- Foreign keys are NOT VALID until post-import orphan checks and explicit validation.")
    for owner, name, foreign_key in foreign_keys:
        label = "fk_" + hashlib.sha256((owner + name + str(foreign_key)).encode()).hexdigest()[:16]
        lines.append("ALTER TABLE " + quote(owner) + "." + quote(name) + " ADD CONSTRAINT " + quote(label)
                     + " FOREIGN KEY (" + quote(foreign_key["from"]) + ") REFERENCES " + quote(owner) + "."
                     + quote(foreign_key["table"]) + " (" + quote(foreign_key["to"]) + ") ON UPDATE "
                     + foreign_key["on_update"] + " ON DELETE " + foreign_key["on_delete"] + " NOT VALID;")
    lines.extend([
        "-- Four source triggers translated. No singleton seeds or business data inserted.",
        "CREATE FUNCTION game.numeric_rank_generation_insert_delete() RETURNS trigger LANGUAGE plpgsql AS $fn$",
        "BEGIN UPDATE game.xiuxian_numeric_rank_generation SET generation=generation+1, exp_generation=exp_generation+1, stone_generation=stone_generation+1 WHERE singleton=1; RETURN NULL; END; $fn$;",
        "CREATE TRIGGER xiuxian_numeric_rank_generation_insert AFTER INSERT ON game.user_xiuxian FOR EACH ROW EXECUTE FUNCTION game.numeric_rank_generation_insert_delete();",
        "CREATE TRIGGER xiuxian_numeric_rank_generation_delete AFTER DELETE ON game.user_xiuxian FOR EACH ROW EXECUTE FUNCTION game.numeric_rank_generation_insert_delete();",
        "CREATE FUNCTION game.numeric_rank_generation_update() RETURNS trigger LANGUAGE plpgsql AS $fn$",
        "BEGIN IF NEW.user_id IS DISTINCT FROM OLD.user_id OR NEW.exp IS DISTINCT FROM OLD.exp OR NEW.stone IS DISTINCT FROM OLD.stone THEN UPDATE game.xiuxian_numeric_rank_generation SET generation=generation+1, exp_generation=exp_generation+CASE WHEN NEW.exp IS DISTINCT FROM OLD.exp THEN 1 ELSE 0 END, stone_generation=stone_generation+CASE WHEN NEW.stone IS DISTINCT FROM OLD.stone THEN 1 ELSE 0 END WHERE singleton=1; END IF; RETURN NULL; END; $fn$;",
        "CREATE TRIGGER xiuxian_numeric_rank_generation_update AFTER UPDATE ON game.user_xiuxian FOR EACH ROW EXECUTE FUNCTION game.numeric_rank_generation_update();",
        "CREATE FUNCTION impart.crystal_exact_write_guard() RETURNS trigger LANGUAGE plpgsql AS $fn$",
        "BEGIN IF NEW.stone_num IS DISTINCT FROM OLD.stone_num AND NEW.stone_num_exact IS NOT DISTINCT FROM OLD.stone_num_exact THEN RAISE EXCEPTION 'crystal balance write requires exact shadow'; END IF; RETURN NEW; END; $fn$;",
        "CREATE TRIGGER impart_crystal_exact_write_guard BEFORE UPDATE OF stone_num ON impart.xiuxian_impart FOR EACH ROW EXECUTE FUNCTION impart.crystal_exact_write_guard();",
        "-- Additional source-only tables, numeric UDFs, runtime-control tables, data conversion,",
        "-- grants, sequence reset and transaction/handler changes are NOT implemented here.",
        "COMMIT;",
    ])
    counters["extra_nocase_indexes"] = len(nocase)
    counters["foreign_keys"] = len(foreign_keys)
    counters["skipped_indexes"] = len(notes["skipped_indexes"])
    if counters["source_tables"] != 535 or counters["explicit_indexes"] + counters["skipped_indexes"] != 110:
        raise ValueError("Unexpected source inventory counts")
    notes["counts"] = counters
    target.write_text("\n".join(lines) + "\n")
    report.write_text(json.dumps(notes, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(counters, ensure_ascii=False))


if __name__ == "__main__":
    main()
