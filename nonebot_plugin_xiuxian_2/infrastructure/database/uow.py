from __future__ import annotations

from contextlib import contextmanager
from collections.abc import Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Mapping

from .mysql_uow import MySQLOperationalError, MySQLUnitOfWork


class _ConnectionOwner:
    """Retention opt-in marker passed to a unit of work.

    MySQL sessions come from the connection pool, so there is no handle to
    retain; the marker only keeps the repositories' construction contract.
    """

    def close(self) -> None:
        """Nothing to release: pooled sessions are managed by the pool."""

    def when_unscoped(self) -> "_ConnectionOwner":
        """This marker, also inside a request scope: pooled sessions are not scoped."""


class ReadOnlyConnectionOwner(_ConnectionOwner):
    """Query-only reader marker."""


class WriteConnectionOwner(_ConnectionOwner):
    """Writable writer marker."""


# Opt-in live projections share one reader marker, including across repository types.
LIVE_PROJECTION_READ_OWNER = ReadOnlyConnectionOwner()
# A separate player marker keeps the live game projection reader distinct.
PLAYER_PROJECTION_READ_OWNER = ReadOnlyConnectionOwner()
PLAYER_ACTIVITY_WRITE_OWNER = WriteConnectionOwner()
IMPART_PROJECTION_READ_OWNER = ReadOnlyConnectionOwner()
# Training and boss settlement use plain writers, unlike the timestamp writer.
STONE_TRAINING_WRITE_OWNER = WriteConnectionOwner()


class _ConnectionScope:
    """Marker of an open request scope.

    MySQL sessions are pooled, so the scope holds no connection; it only lets
    callers and tests observe that a scope never spans an ``await``.
    """

    __slots__ = ("write_owner", "write_database", "reuse_live_readers")

    def __init__(self, write_owner, write_database, reuse_live_readers) -> None:
        self.write_owner = write_owner
        self.write_database = write_database
        self.reuse_live_readers = reuse_live_readers


_CONNECTION_SCOPE: ContextVar[_ConnectionScope | None] = ContextVar("xiuxian_connection_scope", default=None)


class DatabaseUnitOfWork:
    """Transactional unit of work on MySQL.

    Constructing it always yields a :class:`~.mysql_uow.MySQLUnitOfWork`; there
    is no other engine.  When MySQL is not configured or reachable, the error
    is raised when the unit of work is entered, never redirected elsewhere.
    """

    def __new__(cls, *args: Any, **kwargs: Any) -> "MySQLUnitOfWork":
        # AttachedDatabaseUnitOfWork lives in attached_uow.py; match by name.
        if cls.__name__ == "AttachedDatabaseUnitOfWork":
            attachments: dict[str, str | Path] = {}
            positional = list(args)
            if len(positional) > 1:
                attachments.update(dict(positional.pop(1)))
            attachments.update(dict(kwargs.pop("attachments", None) or {}))
            unit = MySQLUnitOfWork(*positional, **kwargs)
            for alias, path in attachments.items():
                unit.attach_database(path, alias)
            return unit
        return MySQLUnitOfWork(*args, **kwargs)

    @staticmethod
    @contextmanager
    def connection_scope(
        *,
        write_owner: WriteConnectionOwner | None = None,
        write_database: str | Path | None = None,
        reuse_live_readers: bool = False,
    ) -> Iterator[None]:
        """Request scope kept for callers; MySQL sessions are pooled, so it is a no-op."""
        if (write_owner is None) != (write_database is None):
            raise ValueError("write_owner and write_database must be specified together")
        if reuse_live_readers and write_owner is None:
            raise ValueError("live reader reuse requires an opt-in writer scope")
        token = _CONNECTION_SCOPE.set(
            _ConnectionScope(write_owner, write_database, reuse_live_readers)
        )
        try:
            yield
        finally:
            _CONNECTION_SCOPE.reset(token)


def is_database_busy(exc: BaseException) -> bool:
    """Whether a storage error means the row or session is contended."""
    return isinstance(exc, MySQLOperationalError)


__all__ = [
    "DatabaseUnitOfWork",
    "ReadOnlyConnectionOwner",
    "WriteConnectionOwner",
    "LIVE_PROJECTION_READ_OWNER",
    "PLAYER_PROJECTION_READ_OWNER",
    "PLAYER_ACTIVITY_WRITE_OWNER",
    "IMPART_PROJECTION_READ_OWNER",
    "STONE_TRAINING_WRITE_OWNER",
    "is_database_busy",
]
