"""Real matcher contracts for opening a time-windowed body-training bath."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from unittest.mock import patch

from tests.parameter_cases_team_leave import integrity
from tests.parameter_cases_team_view import database_projection


NOW = datetime(2026, 11, 21, 12, 30)


def _seed_profile(probe, user_id: str, *, hp: int = 0, last_settlement: datetime = NOW):
    from nonebot_plugin_xiuxian_2.features.tianti_training.repository import (
        TiantiBreakthroughSqlRepository,
    )

    player = probe.context.paths.player_db
    TiantiBreakthroughSqlRepository(player).ensure_profile(user_id)
    probe.seed(
        player,
        "UPDATE tianti_info SET tianti_hp=?,last_settle_time=?,"
        "medicine_last_time=NULL,medicine_end_time=NULL,medicine_effect='0',"
        "medicine_name='' WHERE user_id=?",
        (str(hp), last_settlement.strftime("%Y-%m-%d %H:%M:%S"), user_id),
    )


def _item(module, name: str):
    item_id, definition = module.items.get_data_by_item_name(name)
    assert item_id and definition and definition.get("item_type") == "药材", (name, item_id, definition)
    return item_id, definition


def _replace_inventory(probe, module, user_id: str, name: str, quantity: int) -> int:
    item_id, definition = _item(module, name)
    probe.grant_item(item_id, quantity, uid=user_id)
    return item_id


def _bath_projection(probe, user_id: str = "900001"):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "inventory": probe.rows(
            game,
            "SELECT goods_id,goods_num,bind_num FROM back WHERE user_id=? ORDER BY goods_id",
            (user_id,),
        ),
        "profile": probe.rows(
            player,
            "SELECT tianti_hp,last_settle_time,medicine_last_time,medicine_end_time,"
            "medicine_effect,medicine_name FROM tianti_info WHERE user_id=?",
            (user_id,),
        ),
        "receipts": probe.rows(
            game,
            "SELECT operation_id,user_id,request_json,result_json "
            "FROM tianti_medicine_bath_operations WHERE user_id=? ORDER BY operation_id",
            (user_id,),
        ),
    }


def _clock(at: datetime):
    class FrozenClock:
        @staticmethod
        def now():
            return at

    return FrozenClock()

