"""Isolated, registered OneBot exploration settlement cases."""

import json
import hashlib
from datetime import datetime, timedelta
from random import Random
from types import SimpleNamespace
from unittest.mock import patch

from tests.parameter_cases_map_explore_start import _command, _integrity, _setup


ACTOR = "900001"
NOW = datetime(2026, 11, 22, 14, 0)


def _prepare(probe, marker):
    from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_explore_settlement
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    module, _, _, _, node = _setup(probe)
    with DatabaseUnitOfWork(probe.context.paths.game_db) as uow:
        apply_map_explore_settlement(uow)
    probe.player(stone=10000, user_stamina=87)
    daily = {"date": "2026-11-22", "explore_count": 0, "resource_total_count": 0}
    module.map_application.save_daily_limit(ACTOR, daily)
    start_time = f"2026-11-22 13:00:{marker:02d}"
    state = {
        "running": 1, "node_type": node["type"], "node_name": node["name"],
        "start_time": start_time, "duration_min": 45, "max_duration_min": 20, "interval_min": 20,
        "settlement": "",
    }
    module.map_application.save_explore_status(ACTOR, state)
    return module, state, f"map-explore:{ACTOR}:{start_time}"


class RewardRandom(Random):
    def choices(self, population, weights=None, *, cum_weights=None, k=1):
        if "normal" in population:
            return ["normal"]
        return super().choices(population, weights, cum_weights=cum_weights, k=k)

    def random(self):
        return 0.1


def _projection(probe, operation_id):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    status = probe.rows(player, "SELECT running,node_type,node_name,start_time,duration_min,settlement,max_duration_min,interval_min FROM map_explore_status WHERE user_id=?", (ACTOR,))
    receipt = probe.rows(game, "SELECT payload,stone,rewards FROM map_explore_settlement_operations WHERE operation_id=?", (operation_id,))
    start_time = str(status[0][3]) if status else ""
    settlement = str(status[0][5] or "") if status else ""
    if receipt and not settlement:
        stored = json.loads(receipt[0][0])[1]
        start_time, settlement = str(stored["start_time"]), str(stored["settlement"])
    snapshot_operation = (
        "map-explore-snapshot:" + hashlib.sha256(
            (ACTOR + start_time + settlement).encode("utf-8")
        ).hexdigest()[:32]
    ) if settlement and start_time else ""
    return {
        "wallet": probe.rows(game, "SELECT stone,user_stamina FROM user_xiuxian WHERE user_id=?", (ACTOR,)),
        "items": probe.rows(game, "SELECT goods_id,goods_num,bind_num FROM back WHERE user_id=? ORDER BY goods_id", (ACTOR,)),
        "daily": probe.rows(player, "SELECT date,explore_count,resource_total_count FROM map_daily_limit WHERE user_id=?", (ACTOR,)),
        "status": status,
        "receipt": receipt,
        "ledger": probe.rows(game, "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.explore_settle'", (operation_id,)),
        "snapshot_ledger": probe.rows(game, "SELECT status FROM operation_ledger WHERE operation_id=? AND action='map.explore_settlement_snapshot'", (snapshot_operation,)) if snapshot_operation else [],
    }

