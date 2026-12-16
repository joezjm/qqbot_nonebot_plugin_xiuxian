from __future__ import annotations

from pathlib import Path
from typing import Any

from ...core.numeric import normalize_sect_row
from ...infrastructure.database import DatabaseUnitOfWork
from ...infrastructure.cache.shared_read_cache import process_read_cache, shared_snapshot_key


class SectDirectorySqlRepository:
    def __init__(self, database: str | Path) -> None:
        self.database = str(database)

    def list_with_member_count(self) -> list[tuple[Any, ...]]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(
                "SELECT s.sect_id,s.sect_name,s.sect_scale,"
                # The owner name is a joined column: a text value returned by a scalar
                # subquery arrives as bytes with the pure-Python MySQL connector.
                "MAX(u.user_name) AS user_name,"
                "COUNT(ux.user_id) AS member_count "
                "FROM sects s LEFT JOIN user_xiuxian ux ON s.sect_id=ux.sect_id "
                "LEFT JOIN user_xiuxian u ON u.id=("
                "SELECT MIN(id) FROM user_xiuxian WHERE user_id=s.sect_owner) "
                "GROUP BY s.sect_id"
            )
            return [
                (
                    row["sect_id"],
                    row["sect_name"],
                    row["sect_scale"],
                    row["user_name"],
                    row["member_count"],
                )
                for row in rows
            ]

    def list_active_sect_names(self) -> list[str | None]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(
                "SELECT sect_name FROM sects WHERE sect_owner IS NOT NULL"
            )
            return [row["sect_name"] for row in rows]

    def list_maintenance_sects(self) -> list[tuple[Any, ...]]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(
                "WITH first_sects AS ("
                "SELECT MIN(rowid) AS first_rowid FROM sects GROUP BY sect_id) "
                "SELECT s.sect_id,s.sect_name FROM first_sects f "
                "JOIN sects s ON s.rowid=f.first_rowid ORDER BY s.sect_id"
            )
        return [(row["sect_id"], row["sect_name"]) for row in rows]

    def list_join_display(self) -> list[dict[str, Any]]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            # Legacy schemas may lack the sect primary key; choose one stable row per ID.
            # The original equality rejects collisions in the indexed NUMERIC seek.
            # rowid is spelled out: this statement reads sects and user_xiuxian, so
            # mysql_rewrite.rewrite_rowid leaves it untouched and MySQL rejects it (1054).
            # The owner name is a joined column, not a scalar subquery: with the pure-Python
            # connector (settings use_pure) a text value returned by a subquery arrives as
            # bytes and the list shows b'...'.
            rows = uow.query_all(
                "WITH first_sects AS ("
                "SELECT MIN(sect_id) AS first_rowid FROM sects GROUP BY sect_id) "
                "SELECT s.sect_id,s.sect_name,s.sect_scale,s.closed,s.join_open,"
                "u.user_name AS owner_name,"
                "(SELECT COUNT(*) FROM user_xiuxian WHERE sect_id=s.sect_id) AS member_count "
                "FROM first_sects f JOIN sects s ON s.sect_id=f.first_rowid "
                "LEFT JOIN user_xiuxian u ON u.id=("
                "SELECT MIN(id) FROM user_xiuxian "
                "WHERE CAST(user_id AS NUMERIC)=CAST(s.sect_owner AS NUMERIC) "
                "AND user_id=s.sect_owner) ORDER BY s.sect_id"
            )
            return [normalize_sect_row(row) for row in rows]

    def list_scale_rank(self) -> list[tuple[Any, ...]]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(
                "SELECT sect_id,sect_name,sect_scale FROM sects "
                "WHERE sect_owner IS NOT NULL ORDER BY xiuxian_int_text(sect_scale) COLLATE xiuxian_integer DESC"
            )
        return [(row["sect_id"], row["sect_name"], row["sect_scale"]) for row in rows]

    def list_combat_power_rank(self) -> list[tuple[Any, ...]]:
        key = shared_snapshot_key(self.database, "sect-combat-power-rank-v1", 50)
        return process_read_cache.get_or_load(
            key,
            database_path=self.database,
            ttl=60 * 60,
            loader=self._load_combat_power_rank,
            snapshot=True,
        )

    def _load_combat_power_rank(self) -> list[tuple[Any, ...]]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all(
                "SELECT sect_id,sect_name,combat_power FROM sects "
                "WHERE sect_owner IS NOT NULL ORDER BY xiuxian_int_text(combat_power) COLLATE xiuxian_integer DESC LIMIT 50"
            )
        return [
            (row["sect_id"], row["sect_name"], row["combat_power"]) for row in rows
        ]


__all__ = ["SectDirectorySqlRepository"]
