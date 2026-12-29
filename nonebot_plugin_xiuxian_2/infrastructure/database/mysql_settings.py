"""Connection settings and schema naming for the MySQL backend.

Settings come from the NoneBot ``.env`` files (never from code or the process
environment; see ``infrastructure/config/project_env.py``):

    XIUXIAN_MYSQL_HOST / XIUXIAN_MYSQL_PORT      TCP endpoint, or
    XIUXIAN_MYSQL_SOCKET                          local socket, or
    XIUXIAN_MYSQL_CONFIG                          mysql-connector option file path
    XIUXIAN_MYSQL_USER / XIUXIAN_MYSQL_PASSWORD   credentials
    XIUXIAN_MYSQL_POOL_SIZE                       pooled connections per process
    XIUXIAN_MYSQL_SCHEMA_PREFIX                    put every schema behind a prefix
    XIUXIAN_MYSQL_SCHEMAS_FILE                     schema mapping file (schemas.json)

Schema names live in ``schemas.json`` next to this module, never in code; every
module takes them from the globals here (``GAME_DATA``, ``PLAYER_DATA`` ...).

The prefix (for instance ``test_``, set by the test suite) keeps a dedicated set
of schemas apart from the real ones on the same instance: all access goes
through ``schema_name`` / ``schema_for``, so nothing reaches the real schemas.
Credentials are read, never logged.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from ..config import project_env

SCHEMAS_FILE = Path(project_env.get("XIUXIAN_MYSQL_SCHEMAS_FILE") or Path(__file__).with_name("schemas.json"))

# Logical database names (the historical legacy engine files) and the schemas the
# SQL uses as schema-qualified names, as declared in the mapping file.
KNOWN_SCHEMAS: dict[str, str]
DEFAULT_SCHEMA: str


def _load_schemas() -> tuple[dict[str, str], str]:
    document = json.loads(SCHEMAS_FILE.read_text(encoding="utf-8"))
    schemas = {str(key): str(value) for key, value in document["schemas"].items()}
    default = str(document["default"])
    if not schemas or default not in schemas.values():
        raise ValueError(f"{SCHEMAS_FILE.name}: default 必须是 schemas 中的一个库名")
    return schemas, default


KNOWN_SCHEMAS, DEFAULT_SCHEMA = _load_schemas()

# The globals every module reads schema names from.
GAME_DATA = KNOWN_SCHEMAS["xiuxian.db"]
PLAYER_DATA = KNOWN_SCHEMAS["player.db"]
TRADE_DATA = KNOWN_SCHEMAS["trade.db"]
IMPART_DATA = KNOWN_SCHEMAS["xiuxian_impart.db"]
MESSAGE_DATA = KNOWN_SCHEMAS["message.db"]

BASE_SCHEMAS = frozenset(KNOWN_SCHEMAS.values()) | {DEFAULT_SCHEMA}
_PREFIX_RE = re.compile(r"^[A-Za-z0-9_]{1,24}_$")


class MySQLNotConfigured(RuntimeError):
    """The MySQL backend was selected but no endpoint is configured."""


def schema_prefix() -> str:
    """The schema name prefix from ``.env``; ``""`` for the real schemas."""
    prefix = project_env.get_str("XIUXIAN_MYSQL_SCHEMA_PREFIX")
    if prefix and not _PREFIX_RE.match(prefix):
        raise ValueError("XIUXIAN_MYSQL_SCHEMA_PREFIX 必须形如 test_：字母、数字、下划线，以 _ 结尾")
    return prefix


def schema_name(base: str) -> str:
    """The schema that holds ``base``: the prefixed one when a prefix is set."""
    return schema_prefix() + base if base in BASE_SCHEMAS else base


def schema_for(database: str | Path) -> tuple[str, bool]:
    """Map a logical database name to ``(schema name, is a catalogued name)``.

    The unit of work API is keyed by the historical database file name. The
    five catalogued names map to their schemas; any other name is the game
    database.  Tables exist before the code runs: the plugin never creates or
    replaces a schema.
    """
    raw = str(database)
    if raw.startswith("file:"):
        raw = unquote(urlsplit(raw).path)
    name = Path(raw).name
    if name in KNOWN_SCHEMAS:
        return schema_name(KNOWN_SCHEMAS[name]), True
    return schema_name(DEFAULT_SCHEMA), False


def read_settings() -> dict[str, Any]:
    """mysql-connector connection options from the ``.env`` files.

    MySQL is the only engine, so a missing user or endpoint raises
    :class:`MySQLNotConfigured` instead of yielding inert settings.
    """
    config = {
        "user": project_env.get("XIUXIAN_MYSQL_USER", ""),
        "password": project_env.get("XIUXIAN_MYSQL_PASSWORD", ""),
        "host": project_env.get("XIUXIAN_MYSQL_HOST", "127.0.0.1"),
        "port": int(project_env.get("XIUXIAN_MYSQL_PORT", "3306") or 3306),
        "unix_socket": project_env.get("XIUXIAN_MYSQL_SOCKET") or None,
        "option_files": project_env.get("XIUXIAN_MYSQL_CONFIG") or None,
        "charset": "utf8mb4",
        # The pure-Python connector: the C extension segfaulted when a pooled
        # session was released from a finalizer during garbage collection.
        "use_pure": True,
        "autocommit": False,
        "get_timeout": int(project_env.get("XIUXIAN_MYSQL_CONNECT_TIMEOUT", "10") or 10),
        # Timestamps without a zone are stored and read as UTC; the session must
        # use the same zone or every epoch conversion shifts.
        "time_zone": "+00:00",
        "raise_on_warnings": False,
    }
    if not config["user"] or not (
        config["unix_socket"] or config["option_files"] or project_env.get("XIUXIAN_MYSQL_HOST")
    ):
        raise MySQLNotConfigured(
            "MySQL 未配置：.env 中需要 XIUXIAN_MYSQL_USER 以及 XIUXIAN_MYSQL_SOCKET 或 XIUXIAN_MYSQL_HOST"
        )
    if config["option_files"] and not project_env.contains("XIUXIAN_MYSQL_PASSWORD"):
        # Explicit empty password overrides the option file in mysql-connector.
        del config["password"]
    return config


def pool_size() -> int:
    try:
        return max(1, min(64, int(project_env.get("XIUXIAN_MYSQL_POOL_SIZE", "8") or 8)))
    except ValueError:
        return 8


__all__ = ["BASE_SCHEMAS", "DEFAULT_SCHEMA", "GAME_DATA", "IMPART_DATA", "KNOWN_SCHEMAS", "MESSAGE_DATA", "MySQLNotConfigured", "PLAYER_DATA", "SCHEMAS_FILE", "TRADE_DATA", "pool_size", "read_settings", "schema_for", "schema_name", "schema_prefix"]
