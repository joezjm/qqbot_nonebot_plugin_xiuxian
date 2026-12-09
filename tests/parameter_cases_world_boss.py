"""Scheduled refresh through live player commands and durable battle settlement."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_auction import fire
from tests.parameter_cases_market import FixedClock
from tests.parameter_cases_guishi_return import integrity


@contextmanager
def setup(probe):
    from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
    from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as module
    from nonebot_plugin_xiuxian_2.features.boss.presentation.old_boss_info import OLD_BOSS_INFO
    clock = FixedClock(datetime(2026, 11, 17, 10, tzinfo=timezone.utc))
    config = dict(module.get_boss_config(), Boss生成时间参数={'hours': '1', 'minutes': '0'})
    app = BossApplication(probe.context.paths.game_db, probe.context.paths.player_db,
                          activity_database=probe.context.paths.game_db, full_refresh_config_loader=lambda: config, clock=clock)
    store = OLD_BOSS_INFO(probe.context.paths.data / 'probe-boss-info.json')
    store.read_boss_info()
    with patch.object(module, 'boss_application', app), patch.object(module, 'config', config), \
            patch.object(module, 'get_boss_config', return_value=config), patch.object(module, 'runtime_clock', clock), \
            patch.object(module, '_world_boss_full_refresh_service_instance', None), \
            patch.object(module, 'old_boss_info', store), patch.object(module, 'group_boss', {}), \
            patch.object(module, 'battle_flag', {}), patch.object(module, 'groups', []):
        yield SimpleNamespace(module=module, app=app, clock=clock, config=config, store=store)


def assets(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return (probe.rows(game, 'SELECT user_id,stone,exp,hp,mp,user_stamina FROM user_xiuxian ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM user_cd ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM back ORDER BY user_id,goods_id'),
            probe.rows(game, 'SELECT * FROM world_boss_battle_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM domain_outbox ORDER BY event_id'),
            probe.rows(player, 'SELECT * FROM world_boss_state'),
            probe.rows(player, 'SELECT * FROM world_boss_full_refresh_operations ORDER BY operation_id'),
            probe.rows(player, 'SELECT * FROM boss ORDER BY user_id'),
            probe.rows(player, 'SELECT * FROM boss_limit ORDER BY user_id'),
            probe.rows(player, 'SELECT * FROM xiuxian_tasks ORDER BY user_id'),
            probe.rows(player, 'SELECT * FROM statistics ORDER BY user_id'))


def manual_assets(probe):
    return assets(probe) + (
        probe.rows(probe.context.paths.player_db,
                   'SELECT * FROM world_boss_manual_spawn_operations ORDER BY operation_id'),
        probe.rows(probe.context.paths.trade_db, 'SELECT * FROM auction_player_upload ORDER BY user_id,item_id'),
    )


@contextmanager
def purchase_setup(probe):
    from nonebot_plugin_xiuxian_2.features.boss.purchase_command_application import BossPurchaseCommandApplication
    from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    clock = FixedClock(datetime(2026, 11, 17, 10, tzinfo=timezone.utc))
    config = {"世界积分商品": {}}
    items = {}
    for item_id in range(1, 10):
        config["世界积分商品"][str(item_id)] = {"cost": 10, "weekly_limit": 3 if item_id == 1 else 10}
        items[item_id] = {"name": "灵草", "type": "药材"}
    config["世界积分商品"]["20"] = {"cost": 10, "weekly_limit": 3}
    items[20] = {"name": "限购灵草", "type": "药材"}
    config["世界积分商品"]["21"] = {"cost": 10, "weekly_limit": 10}
    items[21] = {"name": "满仓灵草", "type": "药材"}
    application = BossPurchaseCommandApplication(
        game, player, lambda: config, lambda: {str(item_id): item for item_id, item in items.items()},
        max_goods_num_provider=lambda: 3, clock=clock,
    )
    probe.seed(player,
               "INSERT INTO boss_limit(user_id,integral) VALUES('900001',100) "
               "ON CONFLICT(user_id) DO UPDATE SET integral=excluded.integral")
    boss_columns = {row[1] for row in probe.rows(player, 'PRAGMA table_info("boss")')}
    weekly_table = "boss" if "weekly_purchases" in boss_columns else "boss_weekly_purchases"
    if weekly_table == "boss":
        probe.seed(player,
                   "INSERT INTO boss(user_id,weekly_purchases) VALUES('900001',?) "
                   "ON CONFLICT(user_id) DO UPDATE SET weekly_purchases=excluded.weekly_purchases",
                   (json.dumps({"_last_reset": "2026-11-17"}),))
    else:
        probe.seed(player,
                   "INSERT INTO boss_weekly_purchases(user_id,weekly_purchases) VALUES('900001',?) "
                   "ON CONFLICT(user_id) DO UPDATE SET weekly_purchases=excluded.weekly_purchases",
                   (json.dumps({"_last_reset": "2026-11-17"}),))
    probe.seed(player, "CREATE TABLE IF NOT EXISTS isolated_effect(value TEXT)")
    probe.seed(game, "CREATE TABLE IF NOT EXISTS isolated_effect(value TEXT)")
    with patch.object(module, "boss_purchase_command_application", application):
        yield SimpleNamespace(module=module, application=application, clock=clock, config=config,
                              weekly_table=weekly_table)


def set_weekly(probe, state, purchases):
    table = state.weekly_table
    probe.seed(probe.context.paths.player_db,
               f"INSERT INTO {table}(user_id,weekly_purchases) VALUES('900001',?) "
               "ON CONFLICT(user_id) DO UPDATE SET weekly_purchases=excluded.weekly_purchases",
               (json.dumps({"_last_reset": "2026-11-17", **purchases}),))


def purchase_state(probe, state):
    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    return (
        probe.rows(player, "SELECT integral FROM boss_limit WHERE user_id='900001'"),
        probe.rows(player, f"SELECT weekly_purchases FROM {state.weekly_table} WHERE user_id='900001'"),
        probe.rows(game, "SELECT goods_id,goods_name,goods_type,goods_num,bind_num FROM back WHERE user_id='900001' ORDER BY goods_id"),
        probe.rows(game, "SELECT operation_id,payload,quantity,cost,integral,purchased,inventory FROM boss_purchase_operations ORDER BY operation_id"),
        probe.rows(game, "SELECT operation_id,status FROM operation_ledger WHERE action='boss.purchase' ORDER BY operation_id"),
        probe.rows(game, "SELECT operation_id,status FROM operation_audit WHERE action='boss.purchase' ORDER BY audit_id"),
    )

