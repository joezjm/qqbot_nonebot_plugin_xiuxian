from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Callable

from nonebot.log import logger

from ..clock import SystemClock
from .uow import DatabaseUnitOfWork

# Checksums that other released versions recorded for the same migration. The
# checksum covers the source text of ``apply`` comments included, so a release
# that changed a comment, even when a later release restored it, leaves databases
# created while that release was live with a value the restored text cannot
# match. Each entry is an exact value of a published release and is documented
# here with the commits that produced it; it is never a pattern or a way to
# accept unknown drift.
LEGACY_CHECKSUMS: dict[str, tuple[str, ...]] = {
    # a61f339c reworded a comment inside the function; f9f4337b restored the
    # original text. Databases first migrated between the two recorded this.
    "dungeon.009": ("74db4e97178fb0636c3ee0c7cb65b67672695d0075c61da3a9f055caa42efd69",),
}

@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    apply: Callable[[DatabaseUnitOfWork], None]

    @property
    def checksum(self) -> str:
        import inspect

        try:
            implementation = inspect.getsource(self.apply).strip()
        except (OSError, TypeError):
            code = getattr(self.apply, "__code__", None)
            implementation = repr((getattr(code, "co_code", b""), getattr(code, "co_consts", ())))
        return hashlib.sha256(f"{self.version}:{self.name}:{implementation}".encode()).hexdigest()

    def matches_checksum(self, recorded: Any) -> bool:
        """Whether ``recorded`` is this migration's checksum, or a published one.

        The published ones are listed in ``LEGACY_CHECKSUMS`` and are accepted
        silently here; the caller reports them. Anything else is drift.
        """
        recorded = str(recorded)
        if recorded == self.checksum:
            return True
        return recorded in LEGACY_CHECKSUMS.get(self.version, ())


class MigrationRunner:
    def __init__(self, migrations: list[Migration] | tuple[Migration, ...] = (), *, clock: Any | None = None) -> None:
        self.migrations = tuple(migrations)
        self.clock = clock or SystemClock()
        versions = [migration.version for migration in self.migrations]
        if list(versions) != sorted(set(versions)):
            raise ValueError("migration versions must be unique and monotonic")

    def ensure_schema(self, uow: DatabaseUnitOfWork) -> None:
        uow.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL)"
        )

    def pending(self, uow: DatabaseUnitOfWork) -> tuple[Migration, ...]:
        self.ensure_schema(uow)
        applied = {row["version"] for row in uow.query_all("SELECT version FROM schema_migrations")}
        return tuple(migration for migration in self.migrations if migration.version not in applied)

    def preview(self, uow: DatabaseUnitOfWork) -> list[str]:
        """Return migrations that would run without changing the database.

        ``pending`` is used by the startup path and creates the metadata table
        when necessary.  A dry-run must be genuinely read-only, so it inspects
        the table only when it already exists and validates known checksums.
        """
        table = uow.query_one(
            "SELECT 1 AS present FROM sqlite_master "
            "WHERE type = 'table' AND name = 'schema_migrations'"
        )
        if table is None:
            return [migration.version for migration in self.migrations]
        self.validate_applied(uow)
        applied = {row["version"] for row in uow.query_all("SELECT version FROM schema_migrations")}
        return [migration.version for migration in self.migrations if migration.version not in applied]

    def validate_applied(self, uow: DatabaseUnitOfWork) -> None:
        """Reject checksum drift and versions unknown to this release."""
        self.ensure_schema(uow)
        known = {migration.version: migration for migration in self.migrations}
        for row in uow.query_all("SELECT version, checksum FROM schema_migrations"):
            migration = known.get(str(row["version"]))
            if migration is None:
                # Older releases may have feature migrations that are now
                # owned by a compatibility package; unknown history is kept
                # but never silently rewritten.
                continue
            recorded = str(row["checksum"])
            if not migration.matches_checksum(recorded):
                raise ValueError(f"migration checksum changed: {row['version']}")
            if recorded != migration.checksum:
                self._report_legacy(migration, recorded)

    def _report_legacy(self, migration: Migration, recorded: str) -> None:
        logger.info(
            f"迁移 {migration.version} 记录的是另一已发布版本的校验和 {recorded[:12]}，"
            "两个版本的执行逻辑相同，按已执行处理；库里的值不改写"
        )

    def apply(self, uow: DatabaseUnitOfWork) -> list[str]:
        import time

        self.ensure_schema(uow)
        self.validate_applied(uow)
        applied = {row["version"]: row for row in uow.query_all("SELECT * FROM schema_migrations")}
        changed: list[str] = []
        for migration in self.migrations:
            current = applied.get(migration.version)
            if current:
                recorded = str(current["checksum"])
                if not migration.matches_checksum(recorded):
                    raise ValueError(f"migration checksum changed: {migration.version}")
                # ``validate_applied`` above already reported a legacy value.
                continue
            started = time.monotonic()
            migration.apply(uow)
            elapsed = int((time.monotonic() - started) * 1000)
            uow.execute(
                "INSERT INTO schema_migrations(version, name, checksum, applied_at, duration_ms) VALUES (?, ?, ?, ?, ?)",
                (migration.version, migration.name, migration.checksum, self.clock.now().isoformat(), elapsed),
            )
            changed.append(migration.version)
        return changed


__all__ = ["Migration", "MigrationRunner"]
