from __future__ import annotations

import asyncio
from tests import mysql_client
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class Clock:
    def __init__(self, timestamp=200):
        self.timestamp = timestamp

    def now(self):
        return datetime.fromtimestamp(self.timestamp, timezone.utc)


@pytest.fixture
def application(tmp_path):
    database = tmp_path / "player.db"
    with DatabaseUnitOfWork(database) as uow:
        migrations.apply_dungeon_team_schema(uow)
        migrations.apply_dungeon_explore_player_schema(uow)
        migrations.apply_dungeon_team_members_index(uow)
        migrations.apply_dungeon_team_invite_expiry(uow)
        uow.execute("DROP TRIGGER fail_expire")
        uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",)])
    app = DungeonTeamApplication(database)
    assert app.create("create", "team", "Trial", "leader", "100", "created", 100).status == "applied"
    return app


def insert_invites(app, count=1):
    with DatabaseUnitOfWork(app.repository.database) as uow:
        uow.executemany(
            "INSERT INTO dungeon_team_invites("
            "invite_id,team_id,inviter_id,invitee_id,group_id,created_at,expires_at,bot_id,source_message_id) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            [(f"invite-{i:03}", "team", "leader", f"target-{i}", "100", 100, 160, "bot", f"message-{i}") for i in range(count)],
        )


def row(app, sql, params=()):
    with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
        return uow.query_one(sql, params)


def worker(app, notify, clock=None, **kwargs):
    from nonebot_plugin_xiuxian_2.features.dungeon.invite_expiry import DungeonInviteExpiryWorker

    return DungeonInviteExpiryWorker(app, clock=clock or Clock(), notify=notify, **kwargs)


def test_missing_database_scan_does_not_create_file(tmp_path):
    app = DungeonTeamApplication(tmp_path / "absent.db")
    assert app.due_invites(200).status == "schema_missing"
    assert not Path(app.repository.database).exists()


def test_default_invite_has_no_per_invitation_task_and_scheduler_is_bounded():
    source = Path('nonebot_plugin_xiuxian_2/features/dungeon/presentation/dungeon_commands.py').read_text()
    assert "create_task(expire_team_invite" not in source
    assert 'id="dungeon_team_invite_expiry"' in source
    assert "max_instances=1" in source


@pytest.mark.parametrize("scene", ["group", "channel_group"])
def test_runtime_notification_uses_exact_origin_bot_and_scene(monkeypatch, scene):
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon

    bot = object()
    looked_up = []

    def get_bot(bot_id):
        looked_up.append(bot_id)
        return bot

    delivery = SimpleNamespace(send_to_group=AsyncMock(), send_to_channel=AsyncMock())
    monkeypatch.setattr(dungeon, "get_bot", get_bot)
    monkeypatch.setattr(dungeon, "delivery_service", delivery)
    invite = SimpleNamespace(bot_id="origin", group_id="100", source_message_id="message", notification_scene=scene)
    asyncio.run(dungeon._notify_expired_team_invite(invite))
    assert looked_up == ["origin"]
    chosen = delivery.send_to_channel if scene == "channel_group" else delivery.send_to_group
    other = delivery.send_to_group if scene == "channel_group" else delivery.send_to_channel
    chosen.assert_awaited_once_with(bot, "100", "组队邀请已过期！", source_message_id="message")
    other.assert_not_awaited()


def test_runtime_expiry_job_has_single_instance_and_uses_worker(monkeypatch):
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from nonebot_plugin_xiuxian_2.compatibility.legacy_manifest import FEATURE
    from nonebot_plugin_xiuxian_2.compatibility.scheduler import DeferredScheduler

    assert "dungeon_team_invite_expiry" in {job.id for job in FEATURE.jobs}
    job = dungeon.scheduler.get_job("dungeon_team_invite_expiry")
    if job is None:
        declaration = next(job for job in dungeon.scheduler._pending if job.job_id == "dungeon_team_invite_expiry")
        isolated = DeferredScheduler(AsyncIOScheduler())
        isolated.scheduled_job(*declaration.args, **declaration.kwargs)(declaration.function)
        isolated.activate()
        job = isolated.get_job("dungeon_team_invite_expiry")
    assert (job.max_instances, job.coalesce, job.trigger.interval.total_seconds()) == (1, True, 5)
    instance = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(status="ok", failures=0, notification_failures=0)))
    monkeypatch.setattr(dungeon, "team_invite_expiry_worker", instance)
    asyncio.run(dungeon.expire_pending_team_invites())
    instance.run.assert_awaited_once()


def test_runtime_missing_route_skips_bot_lookup(monkeypatch):
    from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon

    monkeypatch.setattr(dungeon, "get_bot", lambda bot_id: pytest.fail("missing route must not resolve bot"))
    asyncio.run(dungeon._notify_expired_team_invite(SimpleNamespace(bot_id="", group_id="100")))


def test_invite_worker_does_not_import_database_driver():
    from scripts.check_architecture import check_feature_connections

    assert not any("dungeon/invite_expiry.py" in error for error in check_feature_connections())
