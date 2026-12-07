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
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

# SQLite database files and the ATTACH aliases that the SQL already uses as
# schema-qualified names (``player_data.statistics``).
KNOWN_SCHEMAS = {
    "xiuxian.db": "game_data",
    "player.db": "player_data",
    "trade.db": "trade_data",
    "xiuxian_impart.db": "impart_data",
    "message.db": "message_data",
}

_SAFE_NAME_RE = re.compile(r"[^0-9A-Za-z_]")


class MySQLNotConfigured(RuntimeError):
    """The MySQL backend was selected but no endpoint is configured."""


def schema_for(database: str | Path) -> tuple[str, bool]:
    """Map a SQLite database path to ``(schema name, is a catalogued schema)``.

    The unit of work API is keyed by the historical database path. The five
    catalogued files map to their schemas; anything else (mostly temporary
    databases in tests) gets a private ``t_<name>`` schema so that two
    different test files never share tables.
    """
    raw = str(database)
    if raw.startswith("file:"):
        uri = urlsplit(raw)
        if uri.netloc not in ("", "localhost"):
            raise ValueError("ATTACH accepts only local SQLite file URIs")
        raw = unquote(uri.path)
    path = Path(raw)
    name = path.name
    if name in KNOWN_SCHEMAS:
        return KNOWN_SCHEMAS[name], True
    stem = _SAFE_NAME_RE.sub("_", path.stem)[:50] or "db"
    return f"t_{stem}", False


def read_settings() -> dict[str, Any]:
    """mysql-connector connection options from the environment."""
    selected = os.environ.get("XIUXIAN_DB_BACKEND", "").strip().lower() == "mysql"
    config = {
        "user": os.environ.get("XIUXIAN_MYSQL_USER", ""),
        "password": os.environ.get("XIUXIAN_MYSQL_PASSWORD", ""),
        "host": os.environ.get("XIUXIAN_MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("XIUXIAN_MYSQL_PORT", "3306") or 3306),
        "unix_socket": os.environ.get("XIUXIAN_MYSQL_SOCKET") or None,
        "option_files": os.environ.get("XIUXIAN_MYSQL_CONFIG") or None,
        "charset": "utf8mb4",
        "autocommit": False,
        "get_timeout": int(os.environ.get("XIUXIAN_MYSQL_CONNECT_TIMEOUT", "10") or 10),
        # SQLite assumes UTC for a timestamp given without a zone (the
        # 'localtime' modifier is what displays local time); the session must
        # use the same zone or every epoch conversion shifts.
        "time_zone": "+00:00",
        "raise_on_warnings": False,
    }
    if not selected:
        # Nothing selected: return inert settings; nobody will connect.
        return config
    if not config["user"] or not (config["unix_socket"] or config["option_files"] or config["host"]):
        raise MySQLNotConfigured(
            "XIUXIAN_DB_BACKEND=mysql 需要 XIUXIAN_MYSQL_USER 以及 "
            "XIUXIAN_MYSQL_SOCKET 或 XIUXIAN_MYSQL_HOST"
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
