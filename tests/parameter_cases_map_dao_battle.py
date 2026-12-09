"""Exercise the registered dao battle matcher against isolated databases."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch


def _setup(probe):
    from nonebot_plugin_xiuxian_2.features.combat_settlement.migrations import (
        apply_dao_battle_operations,
        apply_dao_battle_record,
    )
    from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stamina_operations
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
    from nonebot_plugin_xiuxian_2.features.map.presentation import map_commands as xiuxian_map

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_base_stamina_operations(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_platform_schema(uow)
        apply_dao_battle_operations(uow)
        apply_dao_battle_record(uow)
    data = xiuxian_map._load_map_data()
    realm = xiuxian_map._all_realms(data)[0]
    heaven = xiuxian_map._heaven_names(data, realm)[0]
    nodes = xiuxian_map._nodes(data, realm, heaven)
    for uid, node in zip(("900001", "900002", "900003"), (nodes[0], nodes[0], nodes[1])):
        xiuxian_map.map_application.save_status(uid, realm, heaven, node["id"], [node["id"]])
    return xiuxian_map, player


async def _invoke(probe, module, number, *, roll=0.0, target="诊断对手", allow_exception=False):
    from types import SimpleNamespace

    probe.clear_cooldowns()
    random_source = SimpleNamespace(random=lambda: roll, randint=lambda low, high: low)
    with patch.object(module, "runtime_random", random_source):
        message = "论道切磋" if target is None else f"论道切磋 {target}"
        return await probe.command("论道切磋", message, number=number,
                                   allow_exception=allow_exception)


def _projection(probe, player):
    return (
        probe.rows(player, "SELECT user_id,total,win,lose FROM dao_record ORDER BY user_id"),
        probe.rows(player, "SELECT operation_id,payload FROM map_dao_battle_operations ORDER BY operation_id"),
    )

