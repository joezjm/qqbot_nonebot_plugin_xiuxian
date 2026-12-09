"""Live command contracts for training shop purchases."""
from __future__ import annotations

import json

from tests.parameter_cases_training_shop import (
    integrity_check,
    projection,
    seed_training,
)


def _today(module):
    return module.runtime_clock.now().date().isoformat()


def _seed(probe, module, *, points=5000, purchased=0):
    today = _today(module)
    weekly = {"_last_reset": today}
    if purchased:
        weekly["1999"] = purchased
    game = probe.context.paths.game_db
    # Keep repeated parameter cases independent: the fixture snapshot does
    # not reset mutations made inside one case.
    seed_training(
        probe,
        "900001",
        points=points,
        weekly_purchases=json.dumps(weekly, separators=(",", ":")),
    )
    return today, weekly


def _purchase_projection(probe):
    game = probe.context.paths.game_db
    player = probe.context.paths.player_db
    return {
        "training": probe.rows(
            player,
            "SELECT points,weekly_purchases FROM training WHERE user_id='900001'",
        ),
        "inventory": probe.rows(
            game,
            "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=1999",
        ),
        "receipts": probe.rows(
            game,
            "SELECT operation_id,payload,quantity,cost,points,purchased,inventory "
            "FROM training_purchase_operations ORDER BY operation_id",
        ),
        "ledger": probe.rows(
            game,
            "SELECT operation_id,action,status,result_json FROM operation_ledger "
            "WHERE operation_id LIKE 'training-purchase:%:900001' ORDER BY operation_id",
        ),
        "audit": probe.rows(
            game,
            "SELECT operation_id,action,status,category FROM operation_audit "
            "WHERE operation_id LIKE 'training-purchase:%:900001' ORDER BY audit_id",
        ),
    }


def _install_trigger(probe, sql, database="game_db"):
    game = getattr(probe.context.paths, database)
    probe.seed(game, sql)
    probe.evidence.setdefault("installed_triggers", []).append(
        probe.rows(game, "SELECT name,sql FROM sqlite_master WHERE type='trigger' ORDER BY name")
    )


def _item(module):
    item = module.training_data.config["商店商品"]["1999"]
    definition = module._items().get_data_by_item_id("1999")
    assert definition and definition["name"] == "渡厄丹"
    return item, definition


async def _run_rejection_recovery(probe, module, trigger, number, expected_text):
    _seed(probe, module)
    trigger_database = "player_db" if "weekly" in trigger else "game_db"
    _install_trigger(probe, trigger, trigger_database)
    before = _purchase_projection(probe)
    before_all = projection(probe)
    failed_reply = await probe.command(
        "历练兑换", "历练兑换 1999", number=number,
        allow_exception=True,
    )
    failed_state = _purchase_projection(probe)
    probe.evidence.update(
        before=before,
        after_failure=failed_state,
        reply=failed_reply,
        full_projection_changed=before_all != projection(probe),
    )
    assert expected_text in failed_reply, failed_reply
    assert "成功兑换" not in failed_reply, failed_reply
    assert failed_state["training"] == before["training"], (before, failed_state)
    assert failed_state["inventory"] == before["inventory"], (before, failed_state)
    assert failed_state["receipts"] == before["receipts"], (before, failed_state)
    assert failed_state["ledger"] and failed_state["ledger"][0][2] in {"started", "needs_reconcile"}, failed_state

    recovered_reply = await probe.command(
        "历练兑换", "历练兑换 1999", number=number
    )
    recovered = _purchase_projection(probe)
    assert "成功兑换渡厄丹×1" in recovered_reply, recovered_reply
    assert recovered["training"][0][0] == 4000, recovered
    assert json.loads(recovered["training"][0][1])["1999"] == 1, recovered
    assert recovered["inventory"] == [(1, 1)], recovered
    assert len(recovered["receipts"]) == 1, recovered
    replay_reply = await probe.command(
        "历练兑换", "历练兑换 1999", number=number
    )
    assert any(word in replay_reply for word in ("已处理", "重复", "无需再次")), replay_reply
    assert _purchase_projection(probe) == recovered
    integrity_check(probe)

