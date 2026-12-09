from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, OutboxStore
from nonebot_plugin_xiuxian_2.infrastructure.database.backup_capacity import InsufficientBackupSpace
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.admin import id_swap_repository as id_swap_repository_module
from nonebot_plugin_xiuxian_2.features.admin.id_swap_repository import ACTION, DATABASE_ORDER, AdminIdSwapSqlRepository
from nonebot_plugin_xiuxian_2.features.admin.migrations import (
    apply_admin_id_swap_operations,
    apply_admin_id_swap_receipts,
    apply_admin_id_update_operations,
    apply_admin_id_update_step_receipts,
)


def _databases(root: Path, *, migrated: bool = True) -> dict[str, Path]:
    result = {key: root / f"{key}.db" for key in DATABASE_ORDER}
    for key, path in result.items():
        with DatabaseUnitOfWork(path) as uow:
            if key == "game_db":
                uow.execute("INSERT INTO user_xiuxian VALUES('u1','one'),('u2','two')")
                uow.execute(
                    "CREATE TABLE player_data(sect_owner TEXT "
                    "REFERENCES user_xiuxian(user_id))"
                )
                uow.execute("INSERT INTO player_data VALUES('u1'),('u2')")
                if migrated:
                    OperationLedger().ensure_schema(uow)
                    OutboxStore().ensure_schema(uow)
                    apply_admin_id_swap_receipts(uow)
                    apply_admin_id_swap_operations(uow)
                    apply_admin_id_update_step_receipts(uow)
                    apply_admin_id_update_operations(uow)
            elif key == "impart_db":
                uow.execute("INSERT INTO user_xiuxian VALUES('u1'),('u2')")
                if migrated:
                    apply_admin_id_swap_receipts(uow)
            elif key == "trade_db":
                uow.execute("INSERT INTO user_xiuxian VALUES('u1'),('u2')")
                if migrated:
                    apply_admin_id_swap_receipts(uow)
            else:
                uow.execute("INSERT INTO user_xiuxian VALUES('u1','u2'),('u2','u1')")
                if migrated:
                    apply_admin_id_swap_receipts(uow)
    return result


def _repository(root: Path, *, migrated: bool = True, **kwargs) -> AdminIdSwapSqlRepository:
    return AdminIdSwapSqlRepository(
        _databases(root, migrated=migrated), root / "players", **kwargs
    )


def _values(database: Path, sql: str) -> list[tuple]:
    with mysql_client.connect(f"file:{database}?mode=ro", uri=True) as connection:
        return connection.execute(sql).fetchall()


class _FailOnceAfterImpart(AdminIdSwapSqlRepository):
    failed = False

    def _after_database_step(self, database_key: str) -> None:
        if database_key == "impart_db" and not self.failed:
            self.failed = True
            raise OSError("injected crash after impart commit")


class _FailOnceDirectoryRename(AdminIdSwapSqlRepository):
    failed = False

    def _rename_directory(self, source: Path, target: Path) -> None:
        if not self.failed:
            self.failed = True
            raise OSError("injected directory interruption")
        super()._rename_directory(source, target)


class _FailOnceAfterDirectoryRename(AdminIdSwapSqlRepository):
    failed = False

    def _rename_directory(self, source: Path, target: Path) -> None:
        super()._rename_directory(source, target)
        if not self.failed:
            self.failed = True
            raise OSError("injected interruption after directory rename")


def test_id_swap_migrations_route_to_exact_four_databases() -> None:
    migrations = build_migrations()
    for key in DATABASE_ORDER:
        versions = {migration.version for migration in migrations_for_database(migrations, key)}
        assert "legacy.admin.003" in versions
    for key in ("player_db", "trade_db", "impart_db"):
        versions = {migration.version for migration in migrations_for_database(migrations, key)}
        assert "legacy.admin.004" not in versions
    game_versions = {
        migration.version for migration in migrations_for_database(migrations, "game_db")
    }
    assert "legacy.admin.004" in game_versions
    assert "legacy.admin.006" in game_versions
    for key in DATABASE_ORDER:
        versions = {migration.version for migration in migrations_for_database(migrations, key)}
        assert "legacy.admin.005" in versions
    for key in ("player_db", "trade_db", "impart_db"):
        versions = {migration.version for migration in migrations_for_database(migrations, key)}
        assert "legacy.admin.006" not in versions
