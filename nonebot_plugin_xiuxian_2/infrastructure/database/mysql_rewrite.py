"""Call-site rewriting for SQLite-only functions and insert forms.

Everything here is pure text work over the *code* parts of a statement
(string literals and comments are never touched). It runs inside
``MySQLUnitOfWork`` before a statement is sent, so the application SQL stays
as it is.
"""

from __future__ import annotations

import re
from typing import Any

from .dialect import sql_segments
from .mysql_functions import ARGUMENTS, RENAMED

# Application SQL uses ``||`` for string concatenation and double quotes for
# identifiers, as SQLite does; MySQL needs both session modes for that.
SESSION_SQL_MODE = (
    "STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,"
    "NO_ENGINE_SUBSTITUTION,PIPES_AS_CONCAT,ANSI_QUOTES"
)


class UnsupportedSql(NotImplementedError):
    """A statement has no safe MySQL equivalent; it must be rewritten by hand."""


# Token following an opening parenthesis up to the matching close. A name that
# follows ``AS`` is a type (``CAST(x AS DATETIME(6))``), never a function call.
_CALL_START_RE = re.compile(r"(?<![\w$.])(?<!\bAS\s)(?<!\bAS\s\s)([A-Za-z_]\w*)\s*\(", re.IGNORECASE)

# ``excluded.x`` (the proposed row) becomes ``VALUES(x)``: with a row alias
# (``AS new``) every unqualified column in the update list is ambiguous between
# the old and the new row, which the application SQL does not qualify.
# ``expr COLLATE xiuxian_integer``: expr is a quoted or plain column path or
# one function call around it.
_EXPR = r"(?:`[^`]+`|\"[^\"]+\"|\[[^\]]+\]|[\w\u4e00-\u9fa5]+)"
_PATH = rf"(?:(?:{_EXPR})(?:\.(?:{_EXPR}))*)"
_COLLATE_RE = re.compile(rf"(?P<expr>(?:[A-Za-z_]\w*\((?:[^()]|\([^()]*\))*\)|{_PATH}))\s+COLLATE\s+xiuxian_integer\b", re.IGNORECASE)

_INSERT_OR_RE = re.compile(r"^\s*INSERT\s+OR\s+(?P<action>IGNORE|REPLACE|ABORT|FAIL|ROLLBACK)\s+INTO\b", re.IGNORECASE)
_ON_CONFLICT_RE = re.compile(r"\bON\s+CONFLICT(?P<target>\s*\([^)]*\))?\s+DO\s+(?P<kind>NOTHING\b|UPDATE\s+SET\b)", re.IGNORECASE)
_RETURNING_RE = re.compile(r"\bRETURNING\b", re.IGNORECASE)
_INSERT_INTO_RE = re.compile(r"^(\s*INSERT\s+)INTO\b", re.IGNORECASE)
_EXCLUDED_RE = re.compile(r"\bexcluded\s*\.\s*(`?)([A-Za-z_]\w*)\1\b(?!\s*\()", re.IGNORECASE)

_SUM = "xiuxian_int_sum"
_SORT_KEYS = {"xiuxian_int_sort_key", "xiuxian_int_sort_key_compact"}
_RANK_DECIMAL = "DECIMAL(65,0)"
_SQLITE_ONLY = {"unixepoch", "json_each", "json_tree"}
# Every function rewrite_functions() has to look at.
_KNOWN_CALLS = set(ARGUMENTS) | set(RENAMED) | _SORT_KEYS | {_SUM, "julianday", "datetime"} | _SQLITE_ONLY


def _close_paren(text: str, start: int) -> int:
    """Index of the ``)`` matching the ``(`` at ``start``."""
    depth = 0
    quote = None
    index = start
    while index < len(text):
        char = text[index]
        if quote:
            if char == quote:
                quote = None
        elif char in {"'", '"', "`"}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise UnsupportedSql("unbalanced parentheses")


def _top_level_commas(inner: str) -> list[int]:
    positions = []
    depth = 0
    quote = None
    for index, char in enumerate(inner):
        if quote:
            if char == quote:
                quote = None
        elif char in {"'", '"', "`"}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            positions.append(index)
    return positions


def _rewrite_call(name: str, arity: int, inner: str) -> str:
    lowered = name.lower()
    if lowered in ARGUMENTS:
        if arity not in ARGUMENTS[lowered]:
            raise UnsupportedSql(f"{name} with {arity} arguments has no MySQL counterpart")
        return f"{lowered}_{arity}({inner})"
    if lowered in RENAMED:
        if arity != RENAMED[lowered]:
            raise UnsupportedSql(f"{name} with {arity} arguments has no MySQL counterpart")
        return f"xiuxian_{lowered}_{arity}({inner})" if lowered == "typeof" else f"strftime_{arity}({inner})"
    if lowered == _SUM:
        # An exact sum. SQLite's aggregate yields NULL for no rows and counts
        # a NULL value as zero when rows exist; DECIMAL sums are exact.
        commas = _top_level_commas(inner)
        first = (inner[: commas[0]] if commas else inner).strip() or "0"
        return (
            "(CASE WHEN COUNT(*) = 0 THEN NULL ELSE "
            f"CAST(COALESCE(SUM(CAST({first} AS {_RANK_DECIMAL})), 0) AS CHAR CHARACTER SET ascii) END)"
        )
    if lowered in _SORT_KEYS:
        # Only used for ordering and size comparisons; a DECIMAL orders the same.
        return f"CAST({inner.strip()} AS {_RANK_DECIMAL})"
    if lowered == "julianday":
        if inner.strip().strip("'\"").lower() == "now":
            moment = "UTC_TIMESTAMP(6)"
        else:
            moment = f"CAST({inner.strip()} AS DATETIME(6))"
        # TIMESTAMPDIFF does not depend on the session time zone (UNIX_TIMESTAMP does).
        # A DOUBLE, as SQLite's julianday() is a float: DECIMAL would reach Python
        # as ``Decimal`` and refuse to multiply with a float.
        return f"CAST(TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', {moment}) / 86400 + 2440587.5 AS DOUBLE)"
    if lowered == "datetime":
        args = [part.strip() for part in inner.split(",")] if inner else []
        if len(args) == 1:
            if args[0].strip("'\"").lower() == "now":
                return "CAST(UTC_TIMESTAMP() AS CHAR CHARACTER SET ascii)"
            return f"CAST({args[0]} AS DATETIME(6))"
        raise UnsupportedSql(f"datetime() with {len(args)} arguments (time modifiers) is not supported")
    if lowered in _SQLITE_ONLY:
        raise UnsupportedSql(f"{name}() is SQLite-only; rewrite the statement for MySQL")
    return name + "(" + inner


def masked(sql: str) -> str:
    """The statement with string literals and comments blanked to spaces.

    Structure (parentheses, commas, identifiers) stays in place, so scanning
    the mask never sees a quote or a keyword inside a literal. Indexes are the
    same as in the original.
    """
    text = str(sql)
    out = list(text)
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        nxt = text[index + 1] if index + 1 < length else ""
        if char in {"'", '"', "`"}:
            end = index + 1
            while end < length:
                if text[end] == char:
                    if end + 1 < length and text[end + 1] == char:
                        end += 2
                        continue
                    end += 1
                    break
                end += 1
            else:
                end = length
            for i in range(index, min(end, length)):
                out[i] = " "
            index = end
        elif char == "-" and nxt == "-":
            end = text.find("\n", index + 2)
            end = length if end < 0 else end
            for i in range(index, end):
                out[i] = " "
            index = end
        elif char == "/" and nxt == "*":
            end = text.find("*/", index + 2)
            end = length if end < 0 else end + 2
            for i in range(index, end):
                out[i] = " "
            index = end
        else:
            index += 1
    return "".join(out)


def _split_top_level(inner: str, mask: str) -> list[tuple[int, int]]:
    """Spans of the top-level comma-separated parts of ``inner``."""
    bounds = [0] + _top_level_commas(mask) + [len(inner)]
    return [(bounds[i] + (1 if i else 0), bounds[i + 1]) for i in range(len(bounds) - 1)]


def rewrite_functions(sql: str) -> str:
    """Rename SQLite function calls to their MySQL counterparts."""
    text = str(sql)
    while True:
        mask = masked(text)
        match = None
        for candidate in _CALL_START_RE.finditer(mask):
            if candidate.group(1).lower() in _KNOWN_CALLS:
                match = candidate
                break
        if match is None:
            break
        open_index = match.end() - 1
        close = _close_paren(mask, open_index)
        inner = text[match.end():close]
        inner_mask = mask[match.end():close]
        arity = len(_top_level_commas(inner_mask)) + 1 if inner.strip() else 0
        replacement = _rewrite_call(match.group(1), arity, inner)
        text = text[:match.start()] + replacement + text[close + 1:]
    return _COLLATE_RE.sub(lambda m: f"CAST({m.group('expr')} AS {_RANK_DECIMAL})", text)


# SQLite names the target of CAST by affinity; MySQL has its own vocabulary.
# INTEGER truncates a fraction in SQLite and rounds in MySQL, which is moot for
# the flag and counter columns the application casts.
_CAST_TARGETS = {
    "integer": "SIGNED",
    "int": "SIGNED",
    "text": "CHAR",
    "real": "DOUBLE",
    "blob": "BINARY",
    "numeric": "DECIMAL(65,6)",
}
_CAST_START_RE = re.compile(r"(?<![\w$.])CAST\s*\(", re.IGNORECASE)
_CAST_TYPE_RE = re.compile(r"\bAS\s+(INTEGER|INT|TEXT|REAL|BLOB|NUMERIC)\s*$", re.IGNORECASE)


def rewrite_casts(sql: str) -> str:
    """``CAST(x AS INTEGER|TEXT|REAL|BLOB|NUMERIC)`` -> the MySQL type names.

    Only the type that closes a ``CAST(...)`` is touched, so a column alias such
    as ``AS text`` and string literals stay as they are.
    """
    text = str(sql)
    while True:
        mask = masked(text)
        replaced = False
        for candidate in _CAST_START_RE.finditer(mask):
            close = _close_paren(mask, candidate.end() - 1)
            inner_mask = mask[candidate.end():close]
            kind = _CAST_TYPE_RE.search(inner_mask)
            if kind is None:
                continue
            begin = candidate.end() + kind.start(1)
            end = candidate.end() + kind.end(1)
            text = text[:begin] + _CAST_TARGETS[kind.group(1).lower()] + text[end:]
            replaced = True
            break
        if not replaced:
            return text


def _code_only(text: str, pattern: re.Pattern) -> re.Match | None:
    """First match of ``pattern`` outside string literals and comments."""
    offset = 0
    for is_code, segment in sql_segments(text):
        if is_code:
            match = pattern.search(segment)
            if match:
                return _ShiftedMatch(match, offset)
        offset += len(segment)
    return None


class _ShiftedMatch:
    """A match inside one code segment, re-based to the whole statement."""

    def __init__(self, match: re.Match, offset: int) -> None:
        self._match = match
        self._offset = offset

    def group(self, *args):
        return self._match.group(*args)

    def start(self) -> int:
        return self._match.start() + self._offset

    def end(self) -> int:
        return self._match.end() + self._offset


def rewrite_insert(sql: str) -> tuple[str, bool]:
    """Turn SQLite insert forms into MySQL ones; report a row-count difference.

    Returns ``(sql, normalize_count)``. SQLite counts one affected row for an
    upsert whether it inserted or updated (MySQL: 2 on update, 0 when nothing
    changed) and one for ``INSERT OR REPLACE`` (MySQL: 2 when a row was
    replaced). When the flag is set the unit of work reports one row whenever
    anything was affected, which is what the application code expects.
    """
    text = str(sql)
    normalize = False
    match = _INSERT_OR_RE.match(text)
    if match:
        action = match.group("action").upper()
        verb = {"IGNORE": "INSERT IGNORE INTO", "REPLACE": "REPLACE INTO"}.get(action, "INSERT INTO")
        normalize = action == "REPLACE"
        text = verb + text[match.end():]
    if _code_only(text, _RETURNING_RE) is not None:
        raise UnsupportedSql("INSERT ... RETURNING is SQLite-only; use LAST_INSERT_ID()")
    conflict = _code_only(text, _ON_CONFLICT_RE)
    if conflict is None:
        return text, normalize
    body = text.rstrip()
    trailing = text[len(body):]
    if not conflict.group("kind").upper().startswith("NOTHING"):
        assignments = body[conflict.end():].strip()  # the match ends after "SET"
        converted = []
        bounds = [0] + _top_level_commas(assignments) + [len(assignments)]
        for index in range(len(bounds) - 1):
            begin = bounds[index] + (1 if index else 0)
            converted.append(_EXCLUDED_RE.sub(r"VALUES(\2)", assignments[begin:bounds[index + 1]].strip()))
        return text[:conflict.start()].rstrip() + " ON DUPLICATE KEY UPDATE " + ", ".join(converted) + trailing, True
    head = text[:conflict.start()].rstrip()
    head = _INSERT_INTO_RE.sub(r"\1IGNORE INTO", head, count=1)
    return head + trailing, False


def rewrite(sql: str) -> tuple[str, bool]:
    sql = rewrite_functions(sql)
    sql = rewrite_casts(sql)
    return rewrite_insert(sql)


__all__ = [
    "SESSION_SQL_MODE",
    "UnsupportedSql",
    "rewrite",
    "rewrite_casts",
    "rewrite_functions",
    "rewrite_insert",
]
