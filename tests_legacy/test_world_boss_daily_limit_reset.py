from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.transaction_service import (
    WorldBossDailyLimitResetService,
)
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import (
    WorldBossDailyLimitResetSqlRepository,
)


def create_service(tmp_path):
    database = tmp_path / "player.db"
    with mysql_client.connect(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.executemany(
            "INSERT INTO boss(user_id,boss_integral,boss_stone,boss_battle_count) VALUES(?,?,?,?)",
            (
                ("u1", 12, 300, 2),
                ("u2", 0, 0, 0),
                ("u3", 8, 100, 1),
            ),
        )
    return database, WorldBossDailyLimitResetService(database)


def reset(service, business_date="2026-07-14", chunk_size=500):
    return service.reset(
        business_date,
        chunk_size=chunk_size,
        updated_at=f"{business_date} 00:01:40",
    )


def read_limits(database):
    with mysql_client.connect(database) as conn:
        return {
            str(row[0]): tuple(int(value or 0) for value in row[1:])
            for row in conn.execute(
                "SELECT user_id,boss_integral,boss_stone,boss_battle_count "
                "FROM boss ORDER BY user_id"
            ).fetchall()
        }


def read_targets(database, business_date="2026-07-14"):
    with mysql_client.connect(database) as conn:
        return conn.execute(
            "SELECT user_id,status,previous_integral,previous_stone,"
            "previous_battle_count FROM world_boss_daily_limit_reset_targets "
            "WHERE business_date=? ORDER BY user_id",
            (business_date,),
        ).fetchall()


def test_feature_reset_reports_missing_startup_schema_without_creating_database(tmp_path):
    database = tmp_path / "missing-player.db"
    result = WorldBossDailyLimitResetSqlRepository(database).reset("2026-07-14")
    assert result.status == "schema_missing"
    assert not result.succeeded
    assert not database.exists()


def test_scheduler_and_admin_entries_share_resumable_daily_service():
    root = Path(__file__).parents[1]
    boss_source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    ).read_text(encoding="utf-8")
    reset_entry = boss_source[
        boss_source.index("async def set_boss_limits_reset(") : boss_source.index(
            "@boss_help.handle"
        )
    ]
    assert "boss_application.reset_daily_limit(" in reset_entry
    assert "await asyncio.sleep(0)" in reset_entry
    assert "boss_limit.reset_limits(" not in reset_entry

    scheduler_source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/scheduler/presentation/scheduler_commands.py'
    ).read_text(encoding="utf-8")
    admin_source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    ).read_text(encoding="utf-8")
    assert 'set_boss_limits_reset)' in scheduler_source
    admin_handler = admin_source[
        admin_source.index("async def boss_reset_(") : admin_source.index(
            "@items_refresh.handle"
        )
    ]
    assert "result = await set_boss_limits_reset()" in admin_handler
    assert "_boss_reset_failure(" in admin_handler
    assert "elif result.succeeded:" in admin_handler
    assert "getattr(result, 'reason', '') or result.status" in admin_handler
    assert "getattr(result, 'subject', '') or result.business_date" in admin_handler

    reset_body = boss_source[
        boss_source.index("async def set_boss_limits_reset(") : boss_source.index("@boss_help.handle")
    ]
    assert "if result.succeeded:" in reset_body
    assert "if not result.succeeded or result.task_status != \"running\":" in reset_body
    assert "getattr(result, 'reason', '') or result.status" in reset_body

    limit_source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/boss_limit.py'
    ).read_text(encoding="utf-8")
    assert "def reset_limits(" not in limit_source


def test_boss_facade_defers_daily_limit_reset_service_construction():
    from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as xiuxian_boss

    assert xiuxian_boss._world_boss_daily_limit_reset_service_instance is None
