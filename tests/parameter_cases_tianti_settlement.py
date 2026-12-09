"""Real matcher probes for Tianti elapsed settlement persistence."""
from __future__ import annotations

import inspect
import json
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch


def _module(probe):
    entry = next(entry for entry in probe.entries if entry["command"] == "炼体结算")
    handler = inspect.unwrap(entry["matcher"].handlers[0].call)
    return sys.modules[handler.__module__]


def _seed(probe, user_id="900001", *, last_settlement="2026-11-21 10:00:00", hp=1000):
    from nonebot_plugin_xiuxian_2.features.tianti_training.repository import (
        TiantiBreakthroughSqlRepository,
    )

    player = probe.context.paths.player_db
    TiantiBreakthroughSqlRepository(player).ensure_profile(user_id)
    probe.seed(
        player,
        "UPDATE tianti_info SET tianti_level=?,tianti_hp=?,last_settle_time=?,"
        "medicine_last_time=NULL,medicine_end_time=NULL,medicine_effect=0,medicine_name='' "
        "WHERE user_id=?",
        ("淬体境一重", hp, last_settlement, user_id),
    )


def _projection(probe, operation_id, user_id="900001"):
    player = probe.context.paths.player_db
    return {
        "profile": probe.rows(
            player,
            "SELECT tianti_level,tianti_hp,last_settle_time FROM tianti_info WHERE user_id=?",
            (user_id,),
        ),
        "receipts": probe.rows(
            player,
            "SELECT operation_id,user_id,sect_level,result_status,detail_json "
            "FROM tianti_settlement_operations WHERE operation_id=?",
            (operation_id,),
        ),
        "ledger": probe.rows(
            player,
            "SELECT status,result_json FROM operation_ledger WHERE operation_id=?",
            (operation_id,),
        ),
        "audit_count": probe.rows(
            player,
            "SELECT COUNT(*) FROM operation_audit WHERE operation_id=? AND action='tianti.settle'",
            (operation_id,),
        ),
    }


def _assert_integrity(probe):
    for manager in (probe.managers[0], probe.managers[1], probe.managers[3]):
        assert manager.conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)


async def _dispatch(
    probe, module, now, number, *, actor="900001", allow_exception=False
):
    probe.clear_cooldowns()
    fixed_clock = SimpleNamespace(now=lambda: now)
    with patch.object(module, "runtime_clock", fixed_clock):
        return await probe.command(
            "炼体结算", number=number, actor=actor, allow_exception=allow_exception
        )

