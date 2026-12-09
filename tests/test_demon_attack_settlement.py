import json
from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.world_events.attack_application import DemonAttackApplication
from nonebot_plugin_xiuxian_2.features.world_events.domain import DemonAttackSettlementResult
from nonebot_plugin_xiuxian_2.features.world_events.migrations import apply_world_events_player
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.compatibility.legacy_demon_attack_settlement import (
    DemonAttackSettlementResult as LegacyDemonAttackSettlementResult,
    DemonAttackSettlementService as LegacyDemonAttackSettlementService,
)
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
    DemonAttackSettlementResult as TransactionDemonAttackSettlementResult,
    DemonAttackSettlementService as TransactionDemonAttackSettlementService,
)


def create_db(path):
    boss = {
        "wave": 1,
        "boss_hp": 1000,
        "boss_max_hp": 1000,
        "battle_hp": 100,
        "battle_max_hp": 100,
        "reward_multiplier": 1.0,
    }
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        apply_world_events_player(uow)
        uow.execute(
            "INSERT INTO world_event_state(user_id,status,event_id,bosses,participants,claimed) "
            "VALUES(?,?,?,?,?,?)",
            ("global", "active", "event-1", json.dumps({"练气境": boss}), "{}", "{}"),
        )
    return boss


def settle(app, boss, operation_id="op-1", participants=None, **kwargs):
    return app.settle(
        operation_id=operation_id,
        event_key="global",
        user_id="10001",
        user_name="测试道友",
        realm="练气境",
        total_damage=1,
        expected_event={"status": "active", "event_id": "event-1"},
        expected_boss=boss,
        expected_participants=participants or {},
        attack_limit=kwargs.get("attack_limit", 3),
        real_hp_multiplier=kwargs.get("real_hp_multiplier", 100),
        max_damage_ratio=kwargs.get("max_damage_ratio", 0.2),
        max_pursuit_ratio=kwargs.get("max_pursuit_ratio", 0.1),
    )


def test_real_entry_uses_feature_owned_replay_and_settlement():
    source = Path('nonebot_plugin_xiuxian_2/features/world_events/presentation/world_events_commands.py').read_text(
        encoding="utf-8"
    )
    start = source.index("async def attack_demon_invasion_")
    handler = source[start:source.index("async def claim_demon_reward_", start)]
    assert "demon_attack_application.get_result(" in handler
    assert "demon_attack_application.settle(" in handler
    assert "_demon_attack_settlement_service" not in handler
    assert "from .transaction_service import DemonAttackSettlementService" not in source

    application = Path("nonebot_plugin_xiuxian_2/features/world_events/attack_application.py").read_text(
        encoding="utf-8"
    )
    repository = Path("nonebot_plugin_xiuxian_2/features/world_events/attack_repository.py").read_text(
        encoding="utf-8"
    )
    assert "DemonAttackSettlementSqlRepository" in application
    assert "DemonAttackSettlementService" not in application
    assert "DatabaseUnitOfWork(self.player_database, immediate=True)" in repository


def test_player_attack_migration_is_scoped_to_player_database():
    migrations = build_migrations()
    game_versions = {item.version for item in migrations_for_database(migrations, "game_db")}
    player_versions = {item.version for item in migrations_for_database(migrations, "player_db")}
    assert "world_events.001" in game_versions
    assert "world_events.002" not in game_versions
    assert "world_events.002" in player_versions


