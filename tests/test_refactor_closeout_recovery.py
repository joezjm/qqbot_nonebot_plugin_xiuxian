from __future__ import annotations

import asyncio
from contextlib import closing
import hashlib
import json
from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.bootstrap import build_runtime_context
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    BackupService,
    DatabaseUnitOfWork,
    Migration,
    MigrationRunner,
    OutboxStore,
    ReconcileService,
)
from nonebot_plugin_xiuxian_2.infrastructure.filesystem import atomic_write
from nonebot_plugin_xiuxian_2.plugin import (
    build_migrations,
    migrations_for_database,
    shutdown,
    startup,
)


def _snapshot(context):
    result = {}
    for spec in context.database.specs():
        with closing(mysql_client.connect(f"{spec.path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
            result[spec.key] = hashlib.sha256("\n".join(conn.iterdump()).encode()).hexdigest()
    result["config"] = hashlib.sha256(context.paths.config_file.read_bytes()).hexdigest()
    return result


def _versions(context, catalog):
    result = {}
    for spec in context.database.specs():
        expected = [migration.version for migration in migrations_for_database(catalog, spec.key)]
        with DatabaseUnitOfWork(spec.path, read_only=True) as uow:
            actual = [str(row["version"]) for row in uow.query_all("SELECT version FROM schema_migrations ORDER BY version")]
            assert actual == expected
            assert MigrationRunner(migrations_for_database(catalog, spec.key)).preview(uow) == []
            assert uow.query_one("PRAGMA integrity_check")["integrity_check"] == "ok"
        result[spec.key] = actual
    with DatabaseUnitOfWork(context.database.path("player_db"), read_only=True) as uow:
        attached = [row["version"] for row in uow.query_all("SELECT version FROM attached_schema_migrations ORDER BY version")]
    assert attached == [f"accessory_package.player_data.00{index}" for index in (1, 2, 3)]
    assert "buff.013" in result["player_db"] and "buff.013" not in result["game_db"]
    assert "game_events.001" in result["player_db"] and "game_events.001" not in result["game_db"]
    assert "economy_ledger.001" in result["game_db"] and "economy_ledger.001" not in result["player_db"]
    return result, attached


def _start_and_stop(context):
    async def run():
        state, readiness, _, lifecycle = await startup(context)
        try:
            report = readiness.report().to_dict()
            assert state.phase.value == "ready", state.error
            assert report["ready"] and all(report["checks"].values())
            assert set(report["checks"]) == {"filesystem", "database", "migrations", "repositories", "jobs", "web"}
            assert context.web_app is None
            return report
        finally:
            stopped = await shutdown(lifecycle)
            assert stopped.phase.value == "stopped"
    return asyncio.run(run())


