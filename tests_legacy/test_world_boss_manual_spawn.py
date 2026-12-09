import json
import importlib
from pathlib import Path
from tests import mysql_client

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.transaction_service import (
    WorldBossManualSpawnService,
)


def test_boss_facade_defers_manual_spawn_service_construction():
    world_boss = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.boss.presentation.boss_commands"
    )
    assert world_boss._world_boss_manual_spawn_service_instance is None


def test_world_boss_manual_spawn_uses_feature_application():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    text = source.read_text(encoding="utf-8")
    assert "boss_application.spawn(" in text


OLD_BOSS = {
    "name": "旧首领", "jj": "练气境", "气血": 1000, "总血量": 1000,
    "真元": 100, "攻击": 100, "max_stone": 5000, "stone": 5000,
}
OTHER_BOSS = {
    "name": "别境首领", "jj": "筑基境", "气血": 2000, "总血量": 2000,
    "真元": 200, "攻击": 200, "max_stone": 8000, "stone": 8000,
}
NEW_BOSS = {
    "name": "新首领", "jj": "练气境", "气血": 1200, "总血量": 1200,
    "真元": 120, "攻击": 120, "max_stone": 6000, "stone": 6000,
}
CONFIG = {
    "Boss名字": ["新首领"],
    "Boss灵石": {"练气境": [6000]},
    "Boss倍率": {"气血": 300, "真元": 10, "攻击": 0.5},
}


def create_service(tmp_path):
    database = tmp_path / "player.db"
    conn = mysql_client.connect(database)
    conn.execute(
        "SELECT 1"

    )
    conn.execute(
        "INSERT INTO world_boss_state VALUES ('global',?,'old')",
        (json.dumps([OLD_BOSS, OTHER_BOSS]),),
    )
    conn.commit()
    conn.close()
    return database, WorldBossManualSpawnService(database, lambda: CONFIG)


def spawn(
    service,
    operation_id="spawn-1",
    expected_revision=0,
    expected=None,
    config=None,
    boss=None,
):
    expected = [OLD_BOSS, OTHER_BOSS] if expected is None else expected
    config = service.config_snapshot(CONFIG, "练气境") if config is None else config
    return service.spawn(
        operation_id=operation_id,
        expected_revision=expected_revision,
        expected_bosses=expected,
        expected_config=config,
        boss=NEW_BOSS if boss is None else boss,
    )


def test_random_and_appointed_entries_share_transaction_without_side_paths():
    path = 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    with open(path, encoding="utf-8") as source_file:
        text = source_file.read()
    helper = text[
        text.index("def _spawn_world_boss(") : text.index(
            "async def generate_all_bosses_task"
        )
    ]
    assert helper.index("boss_application.spawn_result(") < helper.index("createboss_jj(")
    assert "boss_application.spawn_snapshot(" in helper
    assert "boss_application.spawn(" in helper
    assert "_world_boss_manual_spawn_service().snapshot()" not in helper
    assert "_world_boss_manual_spawn_service().spawn(" not in helper
    assert "_world_boss_manual_spawn_service_instance = None" in text
    assert "def _world_boss_manual_spawn_service(" in text

    random_handler = text[
        text.index("async def create_(") : text.index("@create_appoint.handle")
    ]
    appointed_handler = text[
        text.index("@create_appoint.handle") : text.index(
            "@boss_integral_store.handle"
        )
    ]
    for handler in (random_handler, appointed_handler):
        assert "_spawn_world_boss(" in handler
        assert "old_boss_info.save_boss(group_boss)" not in handler
        assert "group_boss[GLOBAL_BOSS_KEY].remove(" not in handler
        assert "group_boss[GLOBAL_BOSS_KEY].append(" not in handler
    assert "world-boss-appointed-spawn:{event_id}" in appointed_handler
