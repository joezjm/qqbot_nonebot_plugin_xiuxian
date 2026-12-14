"""Call-site rewriting for legacy engine-only functions and insert forms.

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
# identifiers, as legacy engine does; MySQL needs both session modes for that.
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
_EXCLUDED_RE = re.compile(
    r'\bexcluded\s*\.\s*(?P<name>`[^`]+`|"[^"]+"|\[[^\]]+\]|[A-Za-z_\u4e00-\u9fa5][\w\u4e00-\u9fa5]*)(?!\s*\()',
    re.IGNORECASE,
)

_SUM = "xiuxian_int_sum"
_SORT_KEYS = {"xiuxian_int_sort_key", "xiuxian_int_sort_key_compact"}
_RANK_DECIMAL = "DECIMAL(65,0)"
_DIALECT_ONLY = {"unixepoch", "json_tree"}
_JSON_CALLS = {"json_extract", "json_type"}
# Every function rewrite_functions() has to look at.
_KNOWN_CALLS = set(ARGUMENTS) | set(RENAMED) | _SORT_KEYS | {_SUM, "julianday", "datetime", "group_concat", "max", "min", "changes", "last_insert_rowid"} | _DIALECT_ONLY | _JSON_CALLS
_JSON_EACH_RE = re.compile(r"(?<![\w$.])json_each\s*\(", re.IGNORECASE)
_JSON_ALIAS_RE = re.compile(r"\s+(?:AS\s+)?(?P<alias>[A-Za-z_]\w*)\b", re.IGNORECASE)
_ROWID_ALIASES = {"xiuxian_impart": "id", "user_xiuxian": "id", "sects": "sect_id", "buffinfo": "id"}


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


def _document_json_type(expression: str) -> str:
    """the legacy engine's type words for a MySQL JSON value, including booleans."""
    kind = f"JSON_TYPE({expression})"
    return (
        f"(CASE {kind} WHEN 'STRING' THEN 'text' WHEN 'BOOLEAN' THEN "
        f"JSON_UNQUOTE({expression}) WHEN 'DOUBLE' THEN 'real' "
        f"WHEN 'DECIMAL' THEN 'real' ELSE LOWER({kind}) END)"
    )


def _rewrite_call(name: str, arity: int, inner: str) -> str:
    lowered = name.lower()
    if lowered in {"changes", "last_insert_rowid"}:
        if arity:
            raise UnsupportedSql(f"{name}() expects no arguments")
        if lowered == "changes":
            # COM_STMT_PREPARE used by the driver resets ROW_COUNT(). The UOW
            # must return its tracked affected-row count for SELECT changes().
            raise UnsupportedSql("changes() requires a standalone SELECT on the unit of work")
        return "LAST_INSERT_ID()"
    if lowered in _JSON_CALLS:
        parts = _split_top_level(inner, masked(inner))
        if len(parts) not in ({1, 2} if lowered == "json_type" else {2}):
            raise UnsupportedSql(f"{name}() has unsupported argument count")
        arguments = [inner[begin:end].strip() for begin, end in parts]
        extracted = f"JSON_EXTRACT({arguments[0]}, {arguments[1]})" if len(arguments) == 2 else arguments[0]
        if lowered == "json_type":
            return _document_json_type(extracted)
        # legacy engine json_extract unwraps strings and yields SQL NULL for JSON null.
        return f"(CASE WHEN JSON_TYPE({extracted}) = 'NULL' THEN NULL ELSE JSON_UNQUOTE({extracted}) END)"
    if lowered in {"max", "min"}:
        if arity > 1:
            return f"{'GREATEST' if lowered == 'max' else 'LEAST'}({inner})"
        return f"{lowered.upper()}({inner})"
    if lowered == "group_concat":
        parts = _split_top_level(inner, masked(inner))
        if len(parts) == 2:
            value, separator = (inner[start:end].strip() for start, end in parts)
            return f"GROUP_CONCAT({value} SEPARATOR {separator})"
        if len(parts) == 1:
            return "GROUP_CONCAT(" + inner + ")"
        raise UnsupportedSql("group_concat() expects one or two arguments")
    if lowered in ARGUMENTS:
        if arity not in ARGUMENTS[lowered]:
            raise UnsupportedSql(f"{name} with {arity} arguments has no MySQL counterpart")
        return f"{lowered}_{arity}({inner})"
    if lowered in RENAMED:
        if arity != RENAMED[lowered]:
            raise UnsupportedSql(f"{name} with {arity} arguments has no MySQL counterpart")
        return f"xiuxian_{lowered}_{arity}({inner})" if lowered == "typeof" else f"strftime_{arity}({inner})"
    if lowered == _SUM:
        # An exact sum. the legacy engine's aggregate yields NULL for no rows and counts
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
        # A DOUBLE, as the legacy engine's julianday() is a float: DECIMAL would reach Python
        # as ``Decimal`` and refuse to multiply with a float.
        return f"CAST(TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', {moment}) / 86400 + 2440587.5 AS DOUBLE)"
    if lowered == "datetime":
        args = [part.strip() for part in inner.split(",")] if inner else []
        if len(args) == 1:
            if args[0].strip("'\"").lower() == "now":
                return "CAST(UTC_TIMESTAMP() AS CHAR CHARACTER SET ascii)"
            return f"CAST({args[0]} AS DATETIME(6))"
        raise UnsupportedSql(f"datetime() with {len(args)} arguments (time modifiers) is not supported")
    if lowered in _DIALECT_ONLY:
        raise UnsupportedSql(f"{name}() is legacy engine-only; rewrite the statement for MySQL")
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


def rewrite_json_each(sql: str) -> str:
    """Expand the legacy engine's array-valued json_each() to MySQL JSON_TABLE().

    Only the array form used by the application's migrations and repositories is
    supported. A path argument selects an array under a document; callers that
    inspect the key, value or type use the legacy engine's zero-based key and unquoted
    scalar values, not JSON_TABLE's one-based ordinality and JSON-encoded value.
    """
    text = str(sql)
    aliases: set[str] = set()
    while True:
        mask = masked(text)
        match = _JSON_EACH_RE.search(mask)
        if match is None:
            break
        end = _close_paren(mask, match.end() - 1)
        arguments = text[match.end():end]
        spans = _split_top_level(arguments, mask[match.end():end])
        if len(spans) not in {1, 2}:
            raise UnsupportedSql("json_each() expects an array and optional path")
        source = arguments[spans[0][0]:spans[0][1]].strip()
        if len(spans) == 2:
            path = arguments[spans[1][0]:spans[1][1]].strip()
            source = f"JSON_EXTRACT({source}, {path})"
        replacement = (
            f"JSON_TABLE({source}, '$[*]' COLUMNS (xiuxian_ordinal FOR ORDINALITY, "
            "xiuxian_value JSON PATH '$'))"
        )
        following = _JSON_ALIAS_RE.match(mask[end + 1:])
        if following and following.group("alias").upper() not in {"WHERE", "JOIN", "ON", "ORDER", "GROUP", "LIMIT", "ELSE"}:
            aliases.add(following.group("alias"))
        else:
            # MySQL requires an alias even for a JSON_TABLE in a scalar subquery.
            replacement += " AS xiuxian_items"
        text = text[:match.start()] + replacement + text[end + 1:]
    for alias in aliases:
        attr = re.compile(rf"\b{re.escape(alias)}\.(?P<name>key|type|value)\b", re.IGNORECASE)
        changes = {
            "key": f"({alias}.xiuxian_ordinal - 1)",
            "value": f"JSON_UNQUOTE({alias}.xiuxian_value)",
            "type": _document_json_type(f"{alias}.xiuxian_value"),
        }
        text = "".join(
            attr.sub(lambda m: changes[m.group("name").lower()], part) if code else part
            for code, part in sql_segments(text)
        )
    return text


def rewrite_rowid(sql: str) -> str:
    """legacy engine INTEGER PRIMARY KEY aliases rowid; MySQL keeps the actual key.

    Tables without such an alias have an invisible physical rowid in the MySQL
    DDL. Only rewrite a statement that addresses a single known alias table;
    mixed-table SQL needs explicit qualification instead of a guessed identity.
    """
    tables = re.findall(
        r'\b(?:FROM|JOIN|UPDATE|INTO)\s+(?:(?:["`]?\w+["`]?)\.)?["`]?([\w]+)',
        sql, re.IGNORECASE,
    )
    names = {table.lower() for table in tables}
    if names == {"sects", "first_sects"} and re.match(r"^\s*WITH\s+first_sects\s+AS\b", sql, re.IGNORECASE):
        # The sect directory uses a CTE named first_sects to select the row
        # with the smallest identity, then joins that CTE back to sects.
        identity = _ROWID_ALIASES["sects"]
    elif len(names) == 1:
        identity = _ROWID_ALIASES.get(next(iter(names)))
    else:
        return sql
    if not identity:
        return sql
    table = next(iter(names - {"first_sects"})) if names else ""
    result = []
    for code, segment in sql_segments(sql):
        if code:
            segment = re.sub(r"\browid\b", identity, segment, flags=re.IGNORECASE)
            if table:
                # MySQL rejects ``SELECT id AS rid,* FROM t``; ``t.*`` keeps
                # the rowid alias in first position, unlike moving ``*``.
                segment = re.sub(r",\s*\*(?=\s+FROM\b)", f", {table}.*", segment, flags=re.IGNORECASE)
        result.append(segment)
    return "".join(result)


def rewrite_functions(sql: str) -> str:
    """Rename legacy engine function calls to their MySQL counterparts."""
    text = str(sql)
    while True:
        mask = masked(text)
        match = None
        for candidate in _CALL_START_RE.finditer(mask):
            name = candidate.group(1)
            # Native MySQL JSON calls generated here must not be rewritten twice.
            if name.lower() not in _KNOWN_CALLS or name in {"JSON_EXTRACT", "JSON_TYPE"}:
                continue
            if name in {"GROUP_CONCAT", "MAX", "MIN"}:
                close = _close_paren(mask, candidate.end() - 1)
                if not _top_level_commas(mask[candidate.end():close]):
                    # Already translated, or a one-argument aggregate.
                    continue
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


# legacy engine names the target of CAST by affinity; MySQL has its own vocabulary.
# INTEGER truncates a fraction in legacy engine and rounds in MySQL, which is moot for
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
    """Turn legacy engine insert forms into MySQL ones; report a row-count difference.

    Returns ``(sql, normalize_count)``. legacy engine counts one affected row for an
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
        raise UnsupportedSql("INSERT ... RETURNING is legacy engine-only; use LAST_INSERT_ID()")
    # The target may be quoted: ``ON CONFLICT("user_id")`` spans several SQL
    # segments, so scanning one code segment at a time misses the entire clause.
    conflict = _ON_CONFLICT_RE.search(masked(text))
    if conflict is None:
        return text, normalize
    body = text.rstrip()
    trailing = text[len(body):]
    if not conflict.group("kind").upper().startswith("NOTHING"):
        assignments = body[conflict.end():].strip()  # the match ends after "SET"
        def proposed(value: str) -> str:
            return _EXCLUDED_RE.sub(
                lambda found: "VALUES(" + (
                    '"' + found.group("name")[1:-1] + '"' if found.group("name").startswith("[")
                    else found.group("name")
                ) + ")", value,
            )

        # MySQL has no ``ON DUPLICATE KEY UPDATE ... WHERE``. Turn the
        # conflict guard into a conditional assignment, retaining a zero-row
        # update on rejection. A column read by the predicate must be updated
        # *last*, as MySQL evaluates assignments from left to right.
        condition = None
        visible = masked(assignments)
        depth = 0
        for match in re.finditer(r"\bWHERE\b|[()]", visible, re.IGNORECASE):
            token = match.group()
            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1
            elif depth == 0:
                condition = proposed(assignments[match.end():].strip())
                assignments = assignments[:match.start()].strip()
                break
        if condition is not None and re.search(r"\?|%s\b", condition, re.IGNORECASE):
            raise UnsupportedSql("conditional upsert with bound parameters in WHERE requires call-site rewrite")
        bounds = [0] + _top_level_commas(assignments) + [len(assignments)]
        converted = []
        deferred = []
        for index in range(len(bounds) - 1):
            begin = bounds[index] + (1 if index else 0)
            assignment = proposed(assignments[begin:bounds[index + 1]].strip())
            if condition is None:
                converted.append(assignment)
                continue
            column = re.match(r'\s*(?P<name>`[^`]+`|"[^"]+"|[A-Za-z_]\w*)\s*=\s*(?P<value>.*)', assignment, re.DOTALL)
            if column is None:
                raise UnsupportedSql("conditional upsert assignment cannot be safely guarded")
            name = column.group("name")
            bare = name.strip('`"')
            safe_name = name
            guarded = f"{safe_name}=IF(({condition}), {column.group('value')}, {safe_name})"
            if re.search(rf"\b[A-Za-z_]\w*\s*\.\s*[`\"]?{re.escape(bare)}[`\"]?\b", condition, re.IGNORECASE):
                deferred.append(guarded)
            else:
                converted.append(guarded)
        if len(deferred) > 1:
            raise UnsupportedSql("conditional upsert predicate references several updated columns")
        return text[:conflict.start()].rstrip() + " ON DUPLICATE KEY UPDATE " + ", ".join(converted + deferred) + trailing, True
    head = text[:conflict.start()].rstrip()
    head = _INSERT_INTO_RE.sub(r"\1IGNORE INTO", head, count=1)
    return head + trailing, False


_DERIVED_START_RE = re.compile(r"\bFROM\s*\(\s*SELECT\b", re.IGNORECASE)
_DERIVED_ALIAS_RE = re.compile(r"\s+(?:AS\s+)?(?P<alias>[A-Za-z_]\w*)\b", re.IGNORECASE)
_DERIVED_FOLLOW = {"WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "JOIN", "LEFT", "RIGHT", "ON", "UNION"}


def rewrite_derived_tables(sql: str) -> str:
    """MySQL requires a name after every FROM (SELECT ...); legacy engine does not."""
    text = sql
    number = 0
    while True:
        mask = masked(text)
        changed = False
        for match in _DERIVED_START_RE.finditer(mask):
            opening = mask.index("(", match.start(), match.end())
            close = _close_paren(mask, opening)
            following = _DERIVED_ALIAS_RE.match(mask[close + 1:])
            if following and following.group("alias").upper() not in _DERIVED_FOLLOW:
                continue
            number += 1
            text = text[:close + 1] + f" AS xiuxian_derived_{number}" + text[close + 1:]
            changed = True
            break
        if not changed:
            return text


def rewrite_is_parameter(sql: str) -> str:
    """the legacy engine's ``column IS ?`` is a NULL-safe equality comparison."""
    result = []
    for code, segment in sql_segments(sql):
        if code:
            segment = re.sub(
                rf"(?P<lhs>{_PATH})\s+IS\s+NOT\s+(?P<rhs>\?|0\b)",
                lambda match: f"NOT ({match.group('lhs')} <=> {match.group('rhs')})",
                segment,
                flags=re.IGNORECASE,
            )
            segment = re.sub(r"\bIS\s+\?", "<=> ?", segment, flags=re.IGNORECASE)
        result.append(segment)
    return "".join(result)


def rewrite(sql: str) -> tuple[str, bool]:
    # the legacy engine's arena column ``rank`` is a reserved window-function keyword in
    # MySQL 8. Quote only bare identifiers, not strings, quoted names or RANK().
    sql = "".join(
        re.sub(r"\brank\b(?!\s*\()", "`rank`", segment, flags=re.IGNORECASE)
        if is_code else segment
        for is_code, segment in sql_segments(sql)
    )
    sql = rewrite_rowid(sql)
    sql = rewrite_is_parameter(sql)
    sql = rewrite_json_each(sql)
    sql = rewrite_functions(sql)
    sql = rewrite_casts(sql)
    sql = rewrite_derived_tables(sql)
    sql = "".join(
        re.sub(r"\bCOLLATE\s+BINARY\b", "COLLATE utf8mb4_bin",
               re.sub(r"\bCOLLATE\s+NOCASE\b", "COLLATE utf8mb4_0900_as_ci", segment,
                      flags=re.IGNORECASE), flags=re.IGNORECASE)
        if is_code else segment
        for is_code, segment in sql_segments(sql)
    )
    return rewrite_insert(sql)


__all__ = [
    "SESSION_SQL_MODE",
    "UnsupportedSql",
    "rewrite",
    "rewrite_casts",
    "rewrite_json_each",
    "rewrite_rowid",
    "rewrite_functions",
    "rewrite_insert",
]
