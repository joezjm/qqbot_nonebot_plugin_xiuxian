"""MySQL stored functions that stand in for the legacy engine-only functions in the SQL.

The application SQL calls ``xiuxian_int_add`` / ``_sub`` / ``_cmp`` / ``_store``
/ ``_text`` / ``_abs``, ``strftime`` and ``typeof`` in about 800 places. legacy engine
has the first group as Python callbacks; on MySQL the same names are stored
functions, so the SQL keeps working unchanged.

MySQL cannot overload a function by argument count, so each arity gets its own
name (``xiuxian_int_add_4``); ``mysql_uow`` rewrites calls to that name. The
aggregate ``xiuxian_int_sum`` has no MySQL counterpart as a function and is
rewritten to ``SUM`` by the unit of work instead.

Semantics copied from ``core/numeric.py``:

* ``NULL`` counts as ``0``.
* A value that is not an exact integer is refused (the legacy engine version raises).
* Results are decimal strings, never floating point.
* Arithmetic never passes through a 64-bit integer.

Stored functions belong to a schema, so they are installed in every schema the
application writes to, whenever such a schema is created or entered.
"""

from __future__ import annotations

import re

IMPORT_SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")

# Bump when a function body changes: schemas whose functions carry another
# version are rebuilt the next time they are entered (before a transaction).
VERSION = 6
VERSION_COMMENT = f"xiuxian-functions:v{VERSION}"

# Parameter lists of every (function, arity) the application SQL uses.
ARGUMENTS: dict[str, dict[int, str]] = {
    "xiuxian_int_add": {2: "a b", 4: "a b ctx_field ctx_subject"},
    "xiuxian_int_sub": {2: "a b", 4: "a b ctx_field ctx_subject"},
    "xiuxian_int_store": {1: "a", 3: "a ctx_field ctx_subject"},
    "xiuxian_int_text": {1: "a", 3: "a ctx_field ctx_subject"},
    "xiuxian_int_abs": {1: "a", 3: "a ctx_field ctx_subject"},
    "xiuxian_int_nonneg": {1: "a"},
    "xiuxian_int_cmp": {2: "a b", 3: "a b strict_mode", 5: "a b strict_mode ctx_field ctx_subject"},
    "xiuxian_crystal_exact_text": {2: "a storage_type"},
    "xiuxian_crystal_precision_state": {2: "a storage_type"},
}

# Functions that exist under a single arity and get a plain rename.
RENAMED = {"typeof": 1, "strftime": 2}

_NUM = "DECIMAL(65,0)"
_TEXT = "VARCHAR(66) CHARACTER SET ascii"
_NOT_EXACT = "'xiuxian: value is not an exact integer'"

# A refusal that names a currency field. ``mysql_uow`` turns this message back
# into the same ``DomainError`` (reason / subject / field) legacy engine raises.
CURRENCY_SIGNAL = "xiuxian:currency|"


def _exact(name: str) -> str:
    """The argument as an exact integer, with NULL read as zero."""
    return f"CAST(COALESCE(CAST({name} AS {_NUM}), 0) AS {_NUM})"


# Text that reads as a number (sign, digits, fraction, exponent). Anything else
# must never reach CAST(... AS DECIMAL): under strict mode that is error 1366
# instead of a value, which would hide the refusal below.
_NUMERIC_TEXT = "'^[ ]*[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?[ ]*$'"


def _not_exact(name: str) -> str:
    """SQL boolean: the (non-NULL) argument is not an exact integer.

    ``'1.5'`` compares unequal to its decimal conversion; ``'12'``, ``'1e5'``
    and integers compare equal; non-numeric text is not exact.
    """
    return f"(CASE WHEN {name} NOT REGEXP {_NUMERIC_TEXT} THEN TRUE ELSE {name} <> CAST({name} AS {_NUM}) END)"


def _refuse(name: str, ctx: bool = False) -> str:
    """SIGNAL when the argument is not an exact integer.

    With ``ctx`` the refusal carries the field and subject the caller passed
    (``xiuxian_int_add(a, b, 'stone', 'actor')``).
    """
    if not ctx:
        return (
            f"  IF {name} IS NOT NULL AND {_not_exact(name)} THEN\n"
            f"    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = {_NOT_EXACT};\n"
            "  END IF;\n"
        )
    return (
        f"  IF {name} IS NOT NULL AND {_not_exact(name)} THEN\n"
        "    BEGIN\n"
        "      DECLARE refusal VARCHAR(128);\n"
        "      IF COALESCE(ctx_field, '') = '' THEN\n"
        f"        SET refusal = {_NOT_EXACT};\n"
        "      ELSE\n"
        f"        SET refusal = LEFT(CONCAT('{CURRENCY_SIGNAL}', ctx_field, '|', COALESCE(ctx_subject, '')), 128);\n"
        "      END IF;\n"
        "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = refusal;\n"
        "    END;\n"
        "  END IF;\n"
    )


def _create(name: str, params: list[tuple[str, str]], returns: str, body: str) -> str:
    declaration = ", ".join(f"{param} {kind}" for param, kind in params)
    return (
        f"CREATE FUNCTION {name}({declaration})\nRETURNS {returns} DETERMINISTIC NO SQL "
        f"COMMENT '{VERSION_COMMENT}'\nBEGIN\n{body}\nEND"
    )


def _params(args: str, kind: str = "VARCHAR(128)") -> list[tuple[str, str]]:
    """Parameters are received as text so that a non-integer is *seen* and
    refused, instead of being rounded silently by a DECIMAL parameter."""
    return [(arg, kind) for arg in args.split()]


def statements() -> list[str]:
    """``CREATE FUNCTION`` statements to run inside each schema."""
    out: list[str] = []

    for name, operator in (("xiuxian_int_add", "+"), ("xiuxian_int_sub", "-")):
        for arity, args in ARGUMENTS[name].items():
            ctx = "ctx_field" in args
            out.append(_create(f"{name}_{arity}", _params(args), _TEXT,
                _refuse("a", ctx) + _refuse("b", ctx)
                + f"  RETURN CAST({_exact('a')} {operator} {_exact('b')} AS CHAR CHARACTER SET ascii);\n"))

    for arity, args in ARGUMENTS["xiuxian_int_store"].items():
        out.append(_create(f"xiuxian_int_store_{arity}", _params(args), _NUM,
                           _refuse("a", "ctx_field" in args) + f"  RETURN {_exact('a')};\n"))
    for arity, args in ARGUMENTS["xiuxian_int_text"].items():
        out.append(_create(f"xiuxian_int_text_{arity}", _params(args), _TEXT,
                           _refuse("a", "ctx_field" in args)
                           + f"  RETURN IF(a IS NULL, NULL, CAST({_exact('a')} AS CHAR CHARACTER SET ascii));\n"))
    for arity, args in ARGUMENTS["xiuxian_int_abs"].items():
        out.append(_create(f"xiuxian_int_abs_{arity}", _params(args), _TEXT,
                           _refuse("a", "ctx_field" in args)
                           + f"  RETURN CAST(ABS({_exact('a')}) AS CHAR CHARACTER SET ascii);\n"))
    out.append(_create("xiuxian_int_nonneg_1", _params("a", "VARCHAR(128)"), _NUM,
                       _refuse("a") + f"  RETURN GREATEST({_exact('a')}, 0);\n"))

    # Comparison: -1 / 0 / 1, as exact_int_compare. An operand that is not a
    # number gives NULL, so a guard built on it can never be satisfied. A bare
    # NULL is distinct and orders below every number (NULL = NULL).
    for arity, args in ARGUMENTS["xiuxian_int_cmp"].items():
        field_check = ""
        if "ctx_field" in args:
            field_check = (
                "  IF COALESCE(ctx_field, '') <> '' THEN\n"
                + _refuse("a", True) + _refuse("b", True)
                + "  END IF;\n"
            )
        out.append(_create(f"xiuxian_int_cmp_{arity}", _params(args), "TINYINT", f"""  DECLARE x {_NUM};
  DECLARE y {_NUM};
{field_check}  IF a IS NOT NULL AND {_not_exact("a")} THEN RETURN NULL; END IF;
  IF b IS NOT NULL AND {_not_exact("b")} THEN RETURN NULL; END IF;
  IF a IS NULL OR b IS NULL THEN RETURN (a IS NOT NULL) - (b IS NOT NULL); END IF;
  SET x = _exact(a); SET y = _exact(b);
  RETURN IF(x > y, 1, IF(x < y, -1, 0));""".replace("_exact(a)", _exact("a")).replace("_exact(b)", _exact("b"))))

    # The crystal-migration helpers: exact decimal storage is always exact.
    out.append(_create("xiuxian_crystal_exact_text_2", _params("a storage_type", "VARCHAR(128)"), _TEXT,
                       f"  RETURN IF(a IS NULL, NULL, CAST(_exact(a) AS CHAR CHARACTER SET ascii));\n".replace("_exact(a)", _exact("a"))))
    out.append(_create("xiuxian_crystal_precision_state_2", _params("a storage_type", "VARCHAR(128)"), "VARCHAR(32)", f"""  IF a IS NULL THEN RETURN 'exact'; END IF;
  IF {_not_exact("a")} THEN RETURN 'invalid_numeric_value'; END IF;
  RETURN 'exact';"""))

    # legacy engine typeof(): exact decimal storage has no REAL rounding, so an
    # integer is 'integer', another number is 'real' and anything else 'text'.
    out.append(_create("xiuxian_typeof_1", _params("a"), "VARCHAR(16)", f"""  IF a IS NULL THEN RETURN 'null'; END IF;
  IF a REGEXP '^-?[0-9]+$' THEN RETURN 'integer'; END IF;
  IF a REGEXP {_NUMERIC_TEXT} THEN RETURN 'real'; END IF;
  RETURN 'text';"""))

    # legacy engine strftime() over the formats the application uses. 'now' is UTC
    # as in legacy engine; %s is whole seconds since the epoch (computed without the
    # session time zone); %f is the legacy engine's SS.SSS; %% is a literal percent.
    # A directive legacy engine does not know makes the whole result NULL there, and
    # does here too.
    out.append(_create("strftime_2", _params("format_string ts", "VARCHAR(255)"), "VARCHAR(255)", """  DECLARE d DATETIME(6);
  DECLARE result VARCHAR(255);
  DECLARE literal CHAR(1) CHARACTER SET ascii DEFAULT CHAR(1 USING ascii);
  IF format_string IS NULL THEN RETURN NULL; END IF;
  IF ts IS NULL OR ts = 'now' THEN SET d = UTC_TIMESTAMP(6); ELSE SET d = CAST(ts AS DATETIME(6)); END IF;
  SET result = REPLACE(format_string, '%%', literal);
  SET result = REPLACE(result, '%Y', DATE_FORMAT(d, '%Y'));
  SET result = REPLACE(result, '%m', DATE_FORMAT(d, '%m'));
  SET result = REPLACE(result, '%d', DATE_FORMAT(d, '%d'));
  SET result = REPLACE(result, '%H', DATE_FORMAT(d, '%H'));
  SET result = REPLACE(result, '%M', DATE_FORMAT(d, '%i'));
  SET result = REPLACE(result, '%S', DATE_FORMAT(d, '%s'));
  SET result = REPLACE(result, '%f', CONCAT(DATE_FORMAT(d, '%s'), '.', LPAD(MICROSECOND(d) DIV 1000, 3, '0')));
  SET result = REPLACE(result, '%s', CAST(TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', CAST(d AS DATETIME)) AS CHAR));
  IF INSTR(result, '%') > 0 THEN RETURN NULL; END IF;
  RETURN REPLACE(result, literal, '%');"""))
    return out


def drop_statements() -> list[str]:
    # Every name ``statements`` creates, plus the un-prefixed names earlier
    # releases installed (``typeof_1``). A created name missing here keeps its
    # old body when the version changes and the rebuild stops on 1304.
    names = {re.match(r"CREATE FUNCTION (\w+)\(", sql).group(1) for sql in statements()}
    names.update(f"{name}_{arity}" for name, arities in ARGUMENTS.items() for arity in arities)
    names.update(f"{name}_{arity}" for name, arity in RENAMED.items())
    return [f"DROP FUNCTION IF EXISTS {name}" for name in sorted(names)]


__all__ = ["ARGUMENTS", "CURRENCY_SIGNAL", "IMPORT_SCHEMAS", "RENAMED", "VERSION_COMMENT", "drop_statements", "statements"]
