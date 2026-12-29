"""Versioned migration for the player web ticket table."""

from ...infrastructure.database import DatabaseUnitOfWork
from .repository import PlayerWebTicketRepository

MIGRATION_VERSION = "player_web.001"


def apply_player_web(uow: DatabaseUnitOfWork) -> None:
    PlayerWebTicketRepository().ensure_schema(uow)


__all__ = ["MIGRATION_VERSION", "apply_player_web"]
