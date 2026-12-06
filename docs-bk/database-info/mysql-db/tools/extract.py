"""S1: Extract every DDL statement from the plugin source, statically.

Read-only. Produces ``_build/ddl.json`` with one record per statement, plus
the migration catalog and the per-database version allow-lists parsed out of
``plugin.py``.

Design notes
------------
* Python already concatenates adjacent string literals at compile time, so an
  AST ``Constant`` holds the full statement. No manual joining needed.
* f-strings are ``JoinedStr`` nodes. We expand ``{name}`` when the name is a
  module-level string constant or a ``for`` loop variable over literals.
  Anything else is reported as unresolved instead of being guessed.
* Both ``CREATE TABLE`` inside a migration and the compatibility-layer
  duplicates are captured; de-duplication happens downstream so the
  ``review.md`` can show every variant.
"""

from __future__ import annotations

import ast
import itertools
import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Iterator

PACKAGE_ROOT = Path(
    "/Users/james23/jameszhou/workplace/github-j/xiuxian-proj/"
    "qqbot_nonebot_plugin_xiuxian/nonebot_plugin_xiuxian_2"
)
PROJECT_ROOT = PACKAGE_ROOT.parent
DOC_ROOT = PROJECT_ROOT / "docs-bk" / "database-info"
OUT_DIR = Path(__file__).resolve().parents[1] / "_build"

# Table and column names appear bare, backtick-quoted, double-quoted or
# bracket-quoted depending on which layer wrote the DDL. All four forms occur.
NAME_TOKEN = r'(?:`[^`]+`|"[^"]+"|\[[^\]]+\]|[\w\u4e00-\u9fa5]+)'
QUALIFIED_TOKEN = rf"{NAME_TOKEN}(?:\.{NAME_TOKEN})?"

CREATE_TABLE_RE = re.compile(
    rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>{QUALIFIED_TOKEN})\s*\(",
    re.IGNORECASE,
)
ALTER_ADD_RE = re.compile(
    rf"ALTER\s+TABLE\s+(?P<name>{QUALIFIED_TOKEN})\s+"
    rf"ADD\s+(?:COLUMN\s+)?(?P<column>{NAME_TOKEN})\s+(?P<definition>.+)",
    re.IGNORECASE | re.DOTALL,
)
CREATE_INDEX_RE = re.compile(
    rf"CREATE\s+(?P<unique>UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    rf"(?P<index>{NAME_TOKEN})\s+ON\s+(?P<table>{QUALIFIED_TOKEN})\s*\((?P<columns>[^)]*)\)",
    re.IGNORECASE | re.DOTALL,
)
CREATE_TRIGGER_RE = re.compile(
    rf"CREATE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>{NAME_TOKEN})",
    re.IGNORECASE,
)


@dataclass
class Statement:
    kind: str  # create_table | alter_add | create_index | create_trigger
    sql: str
    file: str
    lineno: int
    scope: str  # enclosing function name, or "<module>"
    table: str = ""
    column: str = ""
    unresolved: bool = False


@dataclass
class Extraction:
    statements: list[Statement] = field(default_factory=list)
    unresolved_snippets: list[dict[str, Any]] = field(default_factory=list)
    mig_catalog: list[dict[str, str]] = field(default_factory=list)
    allow_lists: dict[str, list[str]] = field(default_factory=dict)
    excluded_game: list[str] = field(default_factory=list)
    scan_stats: dict[str, Any] = field(default_factory=dict)


DDL_HEAD_RE = re.compile(
    r"\b(CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|TRIGGER)\b|ALTER\s+TABLE\b)",
    re.IGNORECASE,
)


def _literal(node: ast.AST) -> Any:
    """Evaluate a literal-only AST node, else raise ``ValueError``."""
    try:
        return ast.literal_eval(node)
    except Exception as exc:  # noqa: BLE001 - any non-literal is "unknown"
        raise ValueError("not a literal") from exc


def _literal_collection(node: ast.AST) -> Any:
    """Evaluate ``{...}``, ``[...]``, ``(...)`` or ``frozenset({...})``."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in {"frozenset", "set", "tuple", "list"} and len(node.args) == 1:
            return _literal_collection(node.args[0])
        raise ValueError("not a literal collection")
    value = _literal(node)
    if isinstance(value, (frozenset, set, tuple, list)):
        return value
    raise ValueError("not a literal collection")


def _module_constants(tree: ast.Module) -> dict[str, Any]:
    """Collect module-level and class-level ``NAME = <literal>`` bindings.

    Class attributes are keyed by bare name (``TABLE``) so ``self.TABLE`` in an
    f-string resolves. Name collisions across classes are rare and only affect
    the compatibility duplicates, which are reviewed downstream anyway.
    """
    consts: dict[str, Any] = {}

    def collect(body: list[ast.stmt]) -> None:
        for node in body:
            if isinstance(node, ast.Assign):
                try:
                    value = _literal(node.value)
                except ValueError:
                    continue
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        consts.setdefault(target.id, value)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.value is None:
                    continue
                try:
                    value = _literal(node.value)
                except ValueError:
                    continue
                consts.setdefault(node.target.id, value)
            elif isinstance(node, ast.ClassDef):
                collect(node.body)

    collect(tree.body)
    return consts


def _values_of(
    node: ast.AST, env: dict[str, list[str]], consts: dict[str, Any]
) -> list[str] | None:
    """Every string value an expression can take, or ``None`` if unknown."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.IfExp):
        left = _values_of(node.body, env, consts)
        right = _values_of(node.orelse, env, consts)
        if left is None or right is None:
            return None
        merged = list(dict.fromkeys(left + right))
        return merged
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        bound = consts.get(node.id)
        if isinstance(bound, str):
            return [bound]
        if isinstance(bound, (list, tuple)) and all(isinstance(i, str) for i in bound):
            return list(bound)
        return None
    if isinstance(node, ast.Attribute):
        bound = consts.get(node.attr)
        if isinstance(bound, str):
            return [bound]
        if isinstance(bound, (list, tuple)) and all(isinstance(i, str) for i in bound):
            return list(bound)
        return None
    if isinstance(node, (ast.Tuple, ast.List)):
        out: list[str] = []
        for element in node.elts:
            got = _values_of(element, env, consts)
            if got is None:
                return None
            out.extend(got)
        return out
    return None


def _expand_variants(
    node: ast.JoinedStr, env: dict[str, list[str]], consts: dict[str, Any]
) -> tuple[list[str], bool]:
    """Expand an f-string into every concrete variant it can take."""
    segments: list[list[str]] = []
    resolved = True
    for value in node.values:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            segments.append([value.value])
            continue
        if isinstance(value, ast.FormattedValue):
            got = _values_of(value.value, env, consts)
            if got is None:
                # Keep the real variable name visible for the review report.
                label = getattr(value.value, "id", None) or getattr(
                    value.value, "attr", None
                ) or "expr"
                segments.append(["{" + label + "}"])
                resolved = False
            else:
                segments.append(got)
            continue
        segments.append(["{expr}"])
        resolved = False

    variants: list[str] = []
    for combo in itertools.product(*segments):
        variants.append("".join(combo))
    return list(dict.fromkeys(variants)), resolved


def _dict_items(node: ast.AST) -> list[tuple[str, str]] | None:
    """Literal ``{"k": "v"}.items()`` or a plain literal dict, as pairs."""
    target = node
    if isinstance(target, ast.Call) and isinstance(target.func, ast.Attribute):
        if target.func.attr == "items":
            target = target.func.value
    if not isinstance(target, ast.Dict):
        return None
    pairs: list[tuple[str, str]] = []
    for key, value in zip(target.keys, target.values):
        if key is None:
            return None
        try:
            key_text = _literal(key)
            value_text = _literal(value)
        except ValueError:
            return None
        if not isinstance(key_text, str) or not isinstance(value_text, str):
            return None
        pairs.append((key_text, value_text))
    return pairs


def _iter_string_nodes(
    tree: ast.Module, consts: dict[str, Any]
) -> Iterator[tuple[int, str, str, bool]]:
    """Yield ``(lineno, scope, text, resolved)`` for every DDL-bearing string.

    Resolution order for ``{name}`` in an f-string: enclosing ``for`` bindings
    (including literal ``dict.items()`` pairs), local literal assignments
    (including ``a if cond else b``), then module/class constants.
    """

    def walk(
        node: ast.AST, scope: str, env: dict[str, list[str]]
    ) -> Iterator[tuple[int, str, str, bool]]:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scope = node.name
            # Pre-scan top-level literal assignments of this function so that
            # ``prefix = "player_data." if attached else ""`` resolves for every
            # statement in the body, not only the ones that follow it.
            for statement in node.body:
                local = statement
                if isinstance(local, (ast.Assign, ast.AnnAssign)):
                    targets = (
                        local.targets
                        if isinstance(local, ast.Assign)
                        else [local.target]
                    )
                    if len(targets) == 1 and isinstance(targets[0], ast.Name):
                        if local.value is not None:
                            values = _values_of(local.value, env, consts)
                            if values:
                                env = {**env, targets[0].id: values}

        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                values = _values_of(node.value, env, consts)
                if values:
                    env = {**env, target.id: values}
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.value is not None:
                values = _values_of(node.value, env, consts)
                if values:
                    env = {**env, node.target.id: values}

        if isinstance(node, ast.For):
            binding: dict[str, list[str]] | None = None
            if isinstance(node.target, ast.Name):
                values = _values_of(node.iter, env, consts)
                if values:
                    binding = {node.target.id: values}
            elif isinstance(node.target, ast.Tuple) and len(node.target.elts) == 2:
                pairs = _dict_items(node.iter)
                if pairs and all(isinstance(e, ast.Name) for e in node.target.elts):
                    first, second = node.target.elts
                    for key, value in pairs:
                        child = {**env, first.id: [key], second.id: [value]}
                        for statement in node.body:
                            yield from walk(statement, scope, child)
                    for statement in node.orelse:
                        yield from walk(statement, scope, env)
                    return
            if binding:
                child = {**env, **binding}
                for statement in node.body:
                    yield from walk(statement, scope, child)
                for statement in node.orelse:
                    yield from walk(statement, scope, env)
                return

        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if DDL_HEAD_RE.search(node.value):
                yield getattr(node, "lineno", 0), scope, node.value, True
            return

        if isinstance(node, ast.JoinedStr):
            variants, resolved = _expand_variants(node, env, consts)
            for variant in variants:
                yield getattr(node, "lineno", 0), scope, variant, resolved
            return

        for child in ast.iter_child_nodes(node):
            yield from walk(child, scope, env)

    yield from walk(tree, "<module>", {})


def _classify(sql: str, lineno: int, scope: str, rel: str, resolved: bool) -> list[Statement]:
    """Turn one SQL blob into structured statements (a blob may hold several)."""
    out: list[Statement] = []
    text = sql.strip()
    if not text:
        return out
    # Documentation strings often mention "CREATE TABLE" in prose. A real DDL
    # statement starts with the keyword.
    if not re.match(r"^(CREATE|ALTER)\b", text, re.IGNORECASE):
        return out

    for match in CREATE_TABLE_RE.finditer(text):
        out.append(
            Statement(
                kind="create_table",
                sql=text,
                file=rel,
                lineno=lineno,
                scope=scope,
                table=_clean_name(match.group("name")),
                unresolved=not resolved,
            )
        )
        return out  # a CREATE TABLE blob is one statement

    for match in ALTER_ADD_RE.finditer(text):
        out.append(
            Statement(
                kind="alter_add",
                sql=text,
                file=rel,
                lineno=lineno,
                scope=scope,
                table=_clean_name(match.group("name")),
                column=_clean_name(match.group("column")),
                unresolved=not resolved,
            )
        )

    for match in CREATE_INDEX_RE.finditer(text):
        out.append(
            Statement(
                kind="create_index",
                sql=text,
                file=rel,
                lineno=lineno,
                scope=scope,
                table=_clean_name(match.group("table")),
                unresolved=not resolved,
            )
        )

    for match in CREATE_TRIGGER_RE.finditer(text):
        out.append(
            Statement(
                kind="create_trigger",
                sql=text,
                file=rel,
                lineno=lineno,
                scope=scope,
                unresolved=not resolved,
            )
        )

    if not out and DDL_HEAD_RE.search(text):
        out.append(
            Statement(
                kind="unclassified",
                sql=text,
                file=rel,
                lineno=lineno,
                scope=scope,
                unresolved=not resolved,
            )
        )
    return out


def _clean_name(name: str) -> str:
    return name.replace("`", "").replace('"', "").strip()


def _parse_plugin_migrations(path: Path) -> tuple[list[dict[str, str]], dict[str, list[str]], list[str]]:
    """Parse the migration catalog and per-database allow-lists from plugin.py."""
    source = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(source)
    catalog: list[dict[str, str]] = []
    allow: dict[str, list[str]] = {}
    excluded: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name == "Migration" and len(node.args) >= 3:
                try:
                    version = _literal(node.args[0])
                    label = _literal(node.args[1])
                    apply_node = node.args[2]
                    apply_name = (
                        apply_node.id if isinstance(apply_node, ast.Name) else "<expr>"
                    )
                except ValueError:
                    continue
                catalog.append(
                    {"version": str(version), "label": str(label), "apply": apply_name}
                )

        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if not isinstance(target, ast.Name):
                continue
            try:
                value = _literal_collection(node.value)
            except ValueError:
                continue
            items = [str(v) for v in value]
            if target.id == "_GAME_DATABASE_EXCLUDED_MIGRATION_VERSIONS":
                excluded = items
            elif target.id.endswith("_MIGRATION_VERSIONS"):
                key = target.id.replace("_MIGRATION_VERSIONS", "").lstrip("_").lower()
                allow[key] = items

    return catalog, allow, excluded


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    extraction = Extraction()
    parse_failures: list[dict[str, str]] = []

    files = sorted(PACKAGE_ROOT.rglob("*.py"))
    for path in files:
        rel = str(path.relative_to(PACKAGE_ROOT))
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
        except SyntaxError as exc:
            parse_failures.append({"file": rel, "error": str(exc)})
            continue

        consts = _module_constants(tree)
        for lineno, scope, text, resolved in _iter_string_nodes(tree, consts):
            statements = _classify(text, lineno, scope, rel, resolved)
            for statement in statements:
                extraction.statements.append(statement)
                if statement.unresolved:
                    extraction.unresolved_snippets.append(
                        {"file": rel, "lineno": lineno, "sql": statement.sql[:300]}
                    )

    catalog, allow, excluded = _parse_plugin_migrations(PACKAGE_ROOT / "plugin.py")
    extraction.mig_catalog = catalog
    extraction.allow_lists = allow
    extraction.excluded_game = excluded

    kinds: dict[str, int] = {}
    for statement in extraction.statements:
        kinds[statement.kind] = kinds.get(statement.kind, 0) + 1

    tables = {s.table for s in extraction.statements if s.kind == "create_table"}
    extraction.scan_stats = {
        "py_files": len(files),
        "parse_failures": parse_failures,
        "statements": len(extraction.statements),
        "by_kind": kinds,
        "distinct_tables": len(tables),
        "migration_versions": len(catalog),
        "allow_list_sizes": {k: len(v) for k, v in allow.items()},
        "excluded_game_versions": len(excluded),
        "unresolved": len(extraction.unresolved_snippets),
    }

    payload = {
        "stats": extraction.scan_stats,
        "migrations": extraction.mig_catalog,
        "allow_lists": extraction.allow_lists,
        "excluded_game": extraction.excluded_game,
        "statements": [asdict(s) for s in extraction.statements],
    }
    out_path = OUT_DIR / "ddl.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(extraction.scan_stats, ensure_ascii=False, indent=2))
    print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
