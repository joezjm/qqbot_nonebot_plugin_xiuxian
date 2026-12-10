from __future__ import annotations
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend

from ...core.numeric import require_exact_integer
from pathlib import Path
from typing import Any

from ...infrastructure.database import DatabaseUnitOfWork
from ...infrastructure.database import backend as db_backend


CANDIDATE_PAGE_SIZE = 256


class MapCandidateReadError(RuntimeError):
    """A failed scan cannot return a biased partial sample."""


class MapRandomTargetSqlQueryRepository:
    """Read map/profile pairs without retaining a connection between calls."""

    def __init__(self, player_database: str | Path, game_database: str | Path) -> None:
        self.player_database = Path(player_database)
        self.game_database = Path(game_database)

    @staticmethod
    def _profile_rowid() -> str:
        # SQLite supports legacy user_xiuxian tables without an id column;
        # in the generated MySQL schema the INTEGER PRIMARY KEY alias is id.
        return "id" if db_backend.get_active_database_backend() == "mysql" else "rowid"

    def upper_rowids(self) -> tuple[int, int] | None:
        try:
            with DatabaseUnitOfWork(self.player_database, read_only=True) as uow:
                uow.attach_database(f"{self.game_database.resolve().as_uri()}?mode=ro", "game_data")
                row = uow.query_one(
                    "SELECT (SELECT MAX(rowid) FROM map_status) AS map_upper,"
                    f"(SELECT MAX({self._profile_rowid()}) FROM {db_backend.GAME_DATA}.user_xiuxian) AS profile_upper"
                )
            if row["map_upper"] is None or row["profile_upper"] is None:
                return None
            return int(row["map_upper"]), int(row["profile_upper"])
        except Exception as exc:
            raise MapCandidateReadError("candidate boundaries unavailable") from exc

    @staticmethod
    def _scope(upper_rowids, position, exclude_user_id):
        profile_id = MapRandomTargetSqlQueryRepository._profile_rowid()
        return (
            f"FROM map_status AS map JOIN {db_backend.GAME_DATA}.user_xiuxian AS profile "
            "ON CAST(profile.user_id AS TEXT)=CAST(map.user_id AS TEXT) "
            "WHERE map.realm=? AND map.heaven=? AND map.node_id=? "
            "AND CAST(map.user_id AS TEXT) COLLATE BINARY<>? "
            f"AND map.rowid<=? AND profile.{profile_id}<=? ",
            (*position, exclude_user_id, *upper_rowids),
        )

    def page(
        self,
        after: tuple[int, int] | None,
        upper_rowids: tuple[int, int],
        position: tuple[str, str, str],
        exclude_user_id: str,
    ) -> list[dict[str, Any]]:
        scope, params = self._scope(upper_rowids, position, exclude_user_id)
        profile_id = self._profile_rowid()
        if after is not None:
            scope += f"AND (map.rowid,profile.{profile_id})>(?,?) "
            params += after
        try:
            with DatabaseUnitOfWork(self.player_database, read_only=True) as uow:
                uow.attach_database(f"{self.game_database.resolve().as_uri()}?mode=ro", "game_data")
                # Numeric metadata only: large profile fields are fetched one at a time.
                rows = uow.query_all(
                    f"SELECT map.rowid AS map_cursor,profile.{profile_id} AS profile_cursor "
                    + scope + f"ORDER BY map.rowid ASC,profile.{profile_id} ASC LIMIT ?",
                    (*params, CANDIDATE_PAGE_SIZE),
                )
            return rows
        except Exception as exc:
            raise MapCandidateReadError("candidate page unavailable") from exc

    def candidate(
        self,
        cursor: tuple[int, int],
        upper_rowids: tuple[int, int],
        position: tuple[str, str, str],
        exclude_user_id: str,
        *,
        expected_user_id: str | None = None,
    ) -> dict[str, Any] | None:
        scope, params = self._scope(upper_rowids, position, exclude_user_id)
        profile_id = self._profile_rowid()
        if expected_user_id is not None:
            scope += "AND CAST(map.user_id AS TEXT) COLLATE BINARY=? "
            params += (str(expected_user_id),)
        try:
            with DatabaseUnitOfWork(self.player_database, read_only=True) as uow:
                uow.attach_database(f"{self.game_database.resolve().as_uri()}?mode=ro", "game_data")
                row = uow.query_one(
                    "SELECT map.user_id,profile.user_name,profile.level,profile.power "
                    + scope + f"AND map.rowid=? AND profile.{profile_id}=? LIMIT 1",
                    (*params, *cursor),
                )
            if row is None:
                return None
            return {
                "user_id": str(row["user_id"]),
                "user_name": str(row["user_name"] or ""),
                "level": str(row["level"] or ""),
                "power": require_exact_integer(row["power"] if row["power"] is not None else 0, field="power", subject="target"),
            }
        except Exception as exc:
            raise MapCandidateReadError("candidate state unavailable") from exc


__all__ = ["MapCandidateReadError", "MapRandomTargetSqlQueryRepository"]
