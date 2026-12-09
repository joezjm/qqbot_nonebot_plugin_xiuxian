from tests import mysql_client

import nonebot
import pytest

nonebot.init()


def test_activity_boss_facade_defers_coop_settlement_service_construction():
    from nonebot_plugin_xiuxian_2.features.activity import activity_boss

    assert activity_boss._activity_boss_coop_settlement_service_instance is None

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityBossCoopSettlementService,
)


def create_database(tmp_path):
    database = tmp_path / "activity.db"
    conn = mysql_client.connect(database)
    conn.commit()
    conn.close()
    return database


def settle(service, operation_id="op", damage=250, expected_hp=1000, expected_count=0):
    return service.settle(
        operation_id, "u", "boss", expected_hp, 1000, expected_count, 3,
        damage, "2026-07-14", "2026-07-14 10:00:00",
        [{"key": "p80", "hp_percent": 80}],
    )


def test_real_entry_passes_event_operation_to_coop_service():
    text = open(
        'nonebot_plugin_xiuxian_2/features/activity/presentation/activity_commands.py', encoding="utf-8"
    ).read()
    handler = text[text.index("@activity_boss_atk_cmd.handle"):text.index("@activity_boss_claim_cmd.handle")]
    assert '_activity_operation_id(event, "boss-item" if raw else "boss-coop", uid)' in handler
    assert '"activity_boss.fight_cooperative_boss", operation_id, uid' in handler
    assert "fight_cooperative_boss(uid, operation_id=operation_id)" not in handler
