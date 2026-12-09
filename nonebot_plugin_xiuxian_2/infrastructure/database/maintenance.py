"""Disk-space measurement and a guarded space reclaim for the MySQL schemas.

Deleting or rewriting rows does not shrink an InnoDB table file at once; the
freed space stays inside the file as ``DATA_FREE`` until the table is rebuilt.
This module makes that explicit instead of implying that "smaller rows" means
"smaller database":

* :func:`database_space` reports the bytes MySQL attributes to the tables of a
  schema and the ``DATA_FREE`` bytes a rebuild could return;
* :func:`reclaim_space` runs ``OPTIMIZE TABLE`` on the tables that hold free
  space, only when a caller asked for it and the volume has enough headroom.

The caller owns the policy (when, once-only marking, logging); this module
only refuses to do something unsafe.  Nothing here creates a schema.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .mysql_settings import read_settings, schema_for
from .mysql_uow import apply_ddl, get_pool

# A rebuild needs roughly the table size again as temporary space; keep a
# safety factor so a nearly-full volume is never the place we discover that.
HEADROOM_FACTOR = 2.2
MIN_HEADROOM_BYTES = 256 * 1024 * 1024


def _quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _table_sizes(schema: str) -> list[tuple[str, int, int, int]]:
    """``(table, data bytes, index bytes, free bytes)`` of the schema's tables."""
    connection = get_pool(read_settings()).get_connection()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT TABLE_NAME, DATA_LENGTH, INDEX_LENGTH, DATA_FREE "
                "FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'",
                (schema,),
            )
            return [
                (str(name), int(data or 0), int(index or 0), int(free or 0))
                for name, data, index, free in cursor.fetchall()
            ]
        finally:
            cursor.close()
    finally:
        connection.close()


def database_space(path: str | Path) -> dict[str, Any]:
    """Return size/free-space accounting for the schema of a logical database."""
    database = Path(path)
    schema = schema_for(database)[0]
    tables = _table_sizes(schema)
    reclaimable = sum(free for _n, _d, _i, free in tables)
    return {
        "path": str(database),
        "schema": schema,
        "exists": bool(tables),
        "file_bytes": sum(data + index for _n, data, index, _f in tables),
        "page_size": 0,
        "page_count": 0,
        "freelist_pages": sum(1 for *_rest, free in tables if free > 0),
        "freelist_bytes": reclaimable,
        "page_unused_bytes": 0,
        "reclaimable_bytes": reclaimable,
    }


def available_bytes(path: str | Path) -> int:
    """Free bytes on the volume holding ``path`` (its nearest existing parent)."""
    target = Path(path)
    while not target.exists() and target != target.parent:
        target = target.parent
    try:
        return int(shutil.disk_usage(str(target)).free)
    except OSError:
        return 0


def reclaim_space(
    path: str | Path,
    *,
    headroom_factor: float = HEADROOM_FACTOR,
    min_headroom_bytes: int = MIN_HEADROOM_BYTES,
    free_bytes: int | None = None,
    require_backup_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Rebuild the tables with free space when it is safe; return before/after sizes.

    ``status`` is one of ``reclaimed`` / ``no_free_pages`` / ``no_headroom`` /
    ``no_backup`` / ``missing`` / ``failed``.  ``failed`` carries ``error``.

    ``require_backup_dir`` implements the deployment's existing backup rule:
    the rebuild only runs when that directory already holds at least one
    snapshot archive.  Without one the reclaim stays pending and a later boot
    retries.
    """
    before = database_space(path)
    if not before["exists"]:
        return {"status": "missing", "before": before, "after": before}
    if before["freelist_pages"] <= 0:
        return {"status": "no_free_pages", "before": before, "after": before}
    if require_backup_dir is not None:
        backup_dir = Path(require_backup_dir)
        has_backup = backup_dir.is_dir() and any(backup_dir.glob("*.zip"))
        if not has_backup:
            return {
                "status": "no_backup",
                "before": before,
                "after": before,
                "backup_dir": str(backup_dir),
            }
    headroom = available_bytes(path) if free_bytes is None else int(free_bytes)
    required = max(int(min_headroom_bytes), int(before["file_bytes"]) * float(headroom_factor))
    if headroom < required:
        return {
            "status": "no_headroom",
            "before": before,
            "after": before,
            "required_bytes": required,
            "available_bytes": headroom,
        }
    schema = str(before["schema"])
    statements = [
        f"OPTIMIZE TABLE {_quote(schema)}.{_quote(name)}"
        for name, _d, _i, free in _table_sizes(schema)
        if free > 0
    ]
    try:
        # OPTIMIZE TABLE rebuilds a table outside any unit of work.
        apply_ddl(path, statements)
    except Exception as exc:  # noqa: BLE001 - reported as a failed reclaim
        return {
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "before": before,
            "after": database_space(path),
        }
    after = database_space(path)
    return {
        "status": "reclaimed",
        "before": before,
        "after": after,
        "reclaimed_bytes": max(0, int(before["file_bytes"]) - int(after["file_bytes"])),
    }


__all__ = ["database_space", "available_bytes", "reclaim_space", "HEADROOM_FACTOR", "MIN_HEADROOM_BYTES"]
