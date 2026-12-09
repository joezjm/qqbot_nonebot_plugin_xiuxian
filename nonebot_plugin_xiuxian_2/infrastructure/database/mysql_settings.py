"""Connection settings and schema naming for the MySQL backend.

Settings come from the environment (never from code):

    XIUXIAN_MYSQL_HOST / XIUXIAN_MYSQL_PORT      TCP endpoint, or
    XIUXIAN_MYSQL_SOCKET                          local socket, or
    XIUXIAN_MYSQL_CONFIG                          mysql-connector option file path
    XIUXIAN_MYSQL_USER / XIUXIAN_MYSQL_PASSWORD   credentials
    XIUXIAN_MYSQL_POOL_SIZE                       pooled connections per process

Credentials are read, never logged.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

# Logical database names (the historical SQLite files) and the schemas the
# SQL already uses as schema-qualified names (``player_data.statistics``).
KNOWN_SCHEMAS = {
    "xiuxian.db": "game_data",
    "player.db": "player_data",
    "trade.db": "trade_data",
    "xiuxian_impart.db": "impart_data",
    "message.db": "message_data",
}

DEFAULT_SCHEMA = "game_data"


class MySQLNotConfigured(RuntimeError):
    """The MySQL backend was selected but no endpoint is configured."""


def schema_for(database: str | Path) -> tuple[str, bool]:
    """Map a logical database name to ``(schema name, is a catalogued name)``.

    The unit of work API is keyed by the historical database file name. The
    five catalogued names map to their schemas; any other name is the game
    database, because the local instance is the only database and nothing is
    created on demand.  Tables exist before the code runs: the plugin never
    creates or replaces a schema.
    """
    raw = str(database)
    if raw.startswith("file:"):
        raw = unquote(urlsplit(raw).path)
    name = Path(raw).name
    if name in KNOWN_SCHEMAS:
        return KNOWN_SCHEMAS[name], True
    return DEFAULT_SCHEMA, False


def read_settings() -> dict[str, Any]:
    """mysql-connector connection options from the environment.

    MySQL is the only engine, so a missing user or endpoint raises
    :class:`MySQLNotConfigured` instead of yielding inert settings.
    """
    config = {
        "user": os.environ.get("XIUXIAN_MYSQL_USER", ""),
        "password": os.environ.get("XIUXIAN_MYSQL_PASSWORD", ""),
        "host": os.environ.get("XIUXIAN_MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("XIUXIAN_MYSQL_PORT", "3306") or 3306),
        "unix_socket": os.environ.get("XIUXIAN_MYSQL_SOCKET") or None,
        "option_files": os.environ.get("XIUXIAN_MYSQL_CONFIG") or None,
        "charset": "utf8mb4",
        # The pure-Python connector: the C extension segfaulted when a pooled
        # session was released from a finalizer during garbage collection.
        "use_pure": True,
        "autocommit": False,
        "get_timeout": int(os.environ.get("XIUXIAN_MYSQL_CONNECT_TIMEOUT", "10") or 10),
        # Timestamps without a zone are stored and read as UTC; the session must
        # use the same zone or every epoch conversion shifts.
        "time_zone": "+00:00",
        "raise_on_warnings": False,
    }
    if not config["user"] or not (
        config["unix_socket"] or config["option_files"] or os.environ.get("XIUXIAN_MYSQL_HOST")
    ):
        raise MySQLNotConfigured(
            "MySQL 未配置：需要 XIUXIAN_MYSQL_USER 以及 XIUXIAN_MYSQL_SOCKET 或 XIUXIAN_MYSQL_HOST"
        )
    if config["option_files"] and "XIUXIAN_MYSQL_PASSWORD" not in os.environ:
        # Explicit empty password overrides the option file in mysql-connector.
        del config["password"]
    return config


def pool_size() -> int:
    try:
        return max(1, min(64, int(os.environ.get("XIUXIAN_MYSQL_POOL_SIZE", "8") or 8)))
    except ValueError:
        return 8


__all__ = ["KNOWN_SCHEMAS", "MySQLNotConfigured", "pool_size", "read_settings", "schema_for"]
