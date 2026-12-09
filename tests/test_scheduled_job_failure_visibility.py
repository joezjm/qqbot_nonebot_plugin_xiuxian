from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

nonebot.init()


def _execute_job(function):
    async def run():
        scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
        outcome = asyncio.get_running_loop().create_future()
        scheduler.add_listener(outcome.set_result, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)
        scheduler.add_job(function, "date", id="isolated-failure-probe")
        scheduler.start()
        try:
            return await asyncio.wait_for(outcome, timeout=5)
        finally:
            scheduler.shutdown(wait=False)

    return asyncio.run(run())


def _sect_database(path, branch):
    from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_operations

    closed = int(branch in {"empty", "no_successor", "inherit"})
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        apply_sect_operations(uow)
        uow.execute(
            "SELECT 1"

        )
        uow.execute("INSERT INTO sects VALUES(1,'test-sect',1,?, ?,1,1,500)",
                    (None if closed else "owner", closed))
        uow.execute(
            "SELECT 1"

        )
        uow.execute("DROP TABLE sect_daily_reset_operations")
        if not closed:
            uow.execute("INSERT INTO user_xiuxian VALUES('owner','test-owner',1,0,1,3,1)")
            uow.execute("INSERT INTO user_cd VALUES('owner','2026-09-01 00:00:00')")
        if branch in {"no_successor", "inherit", "close"}:
            uow.execute("INSERT INTO user_xiuxian VALUES('candidate','test-candidate',1,1,10,3,1)")
            last = "2026-09-01 00:00:00" if branch == "no_successor" else "2026-11-16 00:00:00"
            uow.execute("INSERT INTO user_cd VALUES('candidate',?)", (last,))


def _sect_snapshot(path):
    with DatabaseUnitOfWork(path, read_only=True) as uow:
        return [uow.query_all(f"SELECT * FROM {table} ORDER BY rowid") for table in ("sects", "user_xiuxian", "user_cd")]


def test_puppet_harvest_scheduler_rethrows_repository_failure() -> None:
    from nonebot_plugin_xiuxian_2.features.puppet.presentation import puppet_commands as puppet

    with patch.object(
        puppet.puppet_application,
        "enabled_user_high_watermark",
        side_effect=RuntimeError("puppet db unavailable"),
    ):
        with pytest.raises(RuntimeError, match="puppet db unavailable"):
            asyncio.run(puppet.auto_harvest_scheduled())


def test_dungeon_invite_scheduler_rethrows_worker_failure() -> None:
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon

    worker = SimpleNamespace(run=AsyncMock(side_effect=RuntimeError("invite db unavailable")))
    with patch.object(dungeon, "team_invite_expiry_worker", worker):
        with pytest.raises(RuntimeError, match="invite db unavailable"):
            asyncio.run(dungeon.expire_pending_team_invites())


def test_dungeon_invite_scheduler_rethrows_explicit_failed_result() -> None:
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon

    worker = SimpleNamespace(
        run=AsyncMock(
            return_value=SimpleNamespace(
                status="failed",
                failures=("invite-1",),
                notification_failures=(),
            )
        )
    )
    with patch.object(dungeon, "team_invite_expiry_worker", worker):
        with pytest.raises(RuntimeError, match="失败状态"):
            asyncio.run(dungeon.expire_pending_team_invites())


def test_dungeon_invite_scheduler_defers_busy_scan_without_raising() -> None:
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon

    worker = SimpleNamespace(
        run=AsyncMock(
            return_value=SimpleNamespace(
                status="busy",
                scanned=4,
                applied=1,
                failures=1,
                notification_failures=0,
            )
        )
    )
    with patch.object(dungeon, "team_invite_expiry_worker", worker):
        asyncio.run(dungeon.expire_pending_team_invites())
    worker.run.assert_awaited_once()


def test_newapi_scheduler_rethrows_checkin_failure() -> None:
    from nonebot_plugin_xiuxian_2.features.entertainment.presentation.mod import newapi_scheduler

    with patch.object(
        newapi_scheduler,
        "run_scheduled_auto_checkins",
        new=AsyncMock(side_effect=RuntimeError("newapi unavailable")),
    ):
        with pytest.raises(RuntimeError, match="newapi unavailable"):
            asyncio.run(newapi_scheduler.newapi_auto_checkin_daily())


def test_stamina_scheduler_rethrows_recovery_failure() -> None:
    from nonebot_plugin_xiuxian_2.adapters.nonebot import cooldown as lay_out

    with patch.object(
        lay_out,
        "recover_player_stamina",
        side_effect=RuntimeError("stamina db unavailable"),
    ):
        with pytest.raises(RuntimeError, match="stamina db unavailable"):
            lay_out.limit_all_stamina_()


def test_sect_maintenance_rethrows_outer_failure() -> None:
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as sect

    with patch.object(
        sect.sect_application,
        "list_maintenance_sects",
        side_effect=RuntimeError("sect db unavailable"),
    ):
        with pytest.raises(RuntimeError, match="宗门状态检测失败"):
            asyncio.run(sect.auto_handle_inactive_sect_owners())
