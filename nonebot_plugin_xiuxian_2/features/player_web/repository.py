"""玩家网页端票据表 ``player_web_tickets``（``game_db``）。

只经 ``DatabaseUnitOfWork`` 访问：不用 ``game_storage`` 主连接、不持 ``_conn_lock``、
不清游戏读缓存。MySQL 上表与索引由建表脚本创建（新装 ``10-game_data.sql`` /
``90-indexes.sql``，已有部署 ``91-core-runtime.sql``），迁移里的建表语句只核对存在性。
"""

from __future__ import annotations

from pathlib import Path

from ...infrastructure.database import DatabaseUnitOfWork
from .schemas import ViewTicket

TICKETS_TABLE = "player_web_tickets"
USER_INDEX = "idx_player_web_tickets_user"
EXPIRES_INDEX = "idx_player_web_tickets_expires"

SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS player_web_tickets (
        token_hash TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        user_id TEXT NOT NULL,
        landing TEXT NOT NULL,
        expires_at INTEGER NOT NULL,
        created_at INTEGER NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_player_web_tickets_user ON player_web_tickets(user_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_player_web_tickets_expires ON player_web_tickets(expires_at)",
)

_TICKET_COLUMNS = "token_hash, kind, user_id, landing, expires_at, created_at"


def _ticket(row) -> ViewTicket:
    return ViewTicket(
        token_hash=str(row["token_hash"]),
        kind=str(row["kind"]),
        user_id=str(row["user_id"]),
        landing=str(row["landing"]),
        expires_at=int(row["expires_at"]),
        created_at=int(row["created_at"]),
    )


class PlayerWebTicketRepository:
    """票据读写。每个方法一个独立的工作单元；写入是单语句事务。"""

    def __init__(self, game_database: str | Path | None = None) -> None:
        self._game_database = game_database

    @property
    def game_database(self) -> str | Path:
        if self._game_database is None:
            from ...paths import get_paths

            self._game_database = get_paths().game_db
        return self._game_database

    def ensure_schema(self, uow: DatabaseUnitOfWork) -> None:
        for statement in SCHEMA_STATEMENTS:
            uow.execute(statement)

    def character_exists(self, user_id: str) -> bool:
        with DatabaseUnitOfWork(self.game_database, read_only=True) as uow:
            return uow.query_one("SELECT 1 AS found FROM user_xiuxian WHERE user_id=?", (str(user_id),)) is not None

    def insert(self, ticket: ViewTicket) -> None:
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute(
                f"INSERT INTO player_web_tickets ({_TICKET_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ticket.token_hash,
                    ticket.kind,
                    ticket.user_id,
                    ticket.landing,
                    int(ticket.expires_at),
                    int(ticket.created_at),
                ),
            )

    def find(self, token_hash: str) -> tuple[ViewTicket | None, bool]:
        """按摘要主键查票据；同一只读事务里再查角色是否存在。返回 ``(票据, 角色存在)``。"""
        with DatabaseUnitOfWork(self.game_database, read_only=True) as uow:
            row = uow.query_one(
                f"SELECT {_TICKET_COLUMNS} FROM player_web_tickets WHERE token_hash=?",
                (str(token_hash),),
            )
            if row is None:
                return None, False
            ticket = _ticket(row)
            exists = (
                uow.query_one("SELECT 1 AS found FROM user_xiuxian WHERE user_id=?", (ticket.user_id,)) is not None
            )
            return ticket, exists

    def delete_expired_batch(self, before: int, limit: int) -> int:
        """删除 ``expires_at < before`` 的至多 ``limit`` 行，独立事务；返回删除行数。"""
        with DatabaseUnitOfWork(self.game_database) as uow:
            cursor = uow.execute(
                "DELETE FROM player_web_tickets WHERE expires_at < ? ORDER BY expires_at LIMIT ?",
                (int(before), int(limit)),
            )
            return max(0, int(getattr(cursor, "rowcount", 0) or 0))


__all__ = ["EXPIRES_INDEX", "PlayerWebTicketRepository", "SCHEMA_STATEMENTS", "TICKETS_TABLE", "USER_INDEX"]
