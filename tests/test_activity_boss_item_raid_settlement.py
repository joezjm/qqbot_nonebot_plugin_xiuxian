from tests import mysql_client

import nonebot
import pytest

nonebot.init()


def test_activity_boss_facade_defers_item_raid_settlement_service_construction():
    from nonebot_plugin_xiuxian_2.features.activity import activity_boss

    assert activity_boss._activity_boss_item_raid_settlement_service_instance is None

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityBossItemRaidSettlementService,
)
from nonebot_plugin_xiuxian_2.features.activity.activity_boss import _fixed_item_damage


def create_database(tmp_path, inventory=4):
    database = tmp_path / "activity.db"
    conn = mysql_client.connect(database)
    conn.execute("INSERT INTO activity_item_inventory VALUES('boss','u','firework',?,'')", (inventory,))
    conn.commit()
    conn.close()
    return database


def settle(service, operation_id="item-op", damage=180, expected_inventory=4, expected_hp=500):
    return service.settle(
        operation_id, "u", "boss", "firework", expected_inventory, 2,
        expected_hp, 500, 0, 3, damage, "2026-07-14", "2026-07-14 10:00:00",
        [{"key": "p70", "hp_percent": 70}],
    )


def test_real_entry_passes_event_operation_to_item_service():
    text = open(
        'nonebot_plugin_xiuxian_2/features/activity/presentation/activity_commands.py', encoding="utf-8"
    ).read()
    handler = text[text.index("@activity_boss_atk_cmd.handle"):text.index("@activity_boss_claim_cmd.handle")]
    assert '"activity_boss.use_item_on_boss", operation_id, uid' in handler
    assert "use_item_on_boss(uid, raw, operation_id)" not in handler


def test_item_damage_is_fixed_by_operation_id():
    damage = _fixed_item_damage("same-operation", 100, 500)
    assert damage == _fixed_item_damage("same-operation", 100, 500)
    assert 100 <= damage <= 500
