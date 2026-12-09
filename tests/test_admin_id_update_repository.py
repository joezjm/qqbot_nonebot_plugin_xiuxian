from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, OutboxStore
from nonebot_plugin_xiuxian_2.infrastructure.database.backup_capacity import InsufficientBackupSpace
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.admin import id_update_repository as id_update_repository_module
from nonebot_plugin_xiuxian_2.features.admin.id_swap_repository import DATABASE_ORDER
from nonebot_plugin_xiuxian_2.features.admin.id_update_repository import ACTION, AdminIdUpdateSqlRepository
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
                    "CREATE TABLE player_data(sect_owner TEXT REFERENCES user_xiuxian(user_id))"
                )
                uow.execute("INSERT INTO player_data VALUES('u1')")
                if migrated:
                    OperationLedger().ensure_schema(uow)
                    OutboxStore().ensure_schema(uow)
                    apply_admin_id_swap_receipts(uow)
                    apply_admin_id_swap_operations(uow)
                    apply_admin_id_update_step_receipts(uow)
                    apply_admin_id_update_operations(uow)
            elif key in {"impart_db", "trade_db"}:
                uow.execute("INSERT INTO user_xiuxian VALUES('u1'),('u2')")
                if migrated:
                    apply_admin_id_swap_receipts(uow)
                    apply_admin_id_update_step_receipts(uow)
            else:
                uow.execute("INSERT INTO user_xiuxian VALUES('u1','u1','u1','u1','u1')")
                if migrated:
                    apply_admin_id_swap_receipts(uow)
                    apply_admin_id_update_step_receipts(uow)
    return result


def _repository(root: Path, *, migrated: bool = True, **kwargs) -> AdminIdUpdateSqlRepository:
    return AdminIdUpdateSqlRepository(
        _databases(root, migrated=migrated), root / "players", **kwargs
    )


def _values(database: Path, sql: str) -> list[tuple]:
    with mysql_client.connect(f"file:{database}?mode=ro", uri=True) as connection:
        return connection.execute(sql).fetchall()


class _FailOnceAfterImpart(AdminIdUpdateSqlRepository):
    failed = False

    def _after_database_step(self, database_key: str) -> None:
        if database_key == "impart_db" and not self.failed:
            self.failed = True
            raise OSError("injected crash after impart commit")


class _FailAfterDirectoryRename(AdminIdUpdateSqlRepository):
    failed = False

    def _rename_directory(self, source: Path, target: Path) -> None:
        source.rename(target)
        if not self.failed:
            self.failed = True
            raise OSError("injected crash after directory rename")


def test_update_migrations_route_receipts_and_plan_to_intended_databases() -> None:
    migrations = build_migrations()
    for key in DATABASE_ORDER:
        versions = {item.version for item in migrations_for_database(migrations, key)}
        assert "legacy.admin.005" in versions
    game_versions = {item.version for item in migrations_for_database(migrations, "game_db")}
    assert "legacy.admin.006" in game_versions
    for key in ("player_db", "trade_db", "impart_db"):
        versions = {item.version for item in migrations_for_database(migrations, key)}
        assert "legacy.admin.006" not in versions


def test_default_handler_routes_id_update_through_admin_application() -> None:
    source = Path('nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py').read_text(encoding="utf-8")
    handler = source.split("async def update_id_cmd_", 1)[1].split("@swap_id_cmd.handle", 1)[0]
    assert "admin_application.update_user_id" in handler
    assert "migrate_single_user_id" not in handler
