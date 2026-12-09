"""Real matcher contracts for cross-database stone body training."""
from __future__ import annotations

import json

from tests.parameter_cases_team_leave import integrity


def _ensure_profile(probe, user_id="900001"):
    from nonebot_plugin_xiuxian_2.features.tianti_training.repository import (
        TiantiBreakthroughSqlRepository,
    )

    TiantiBreakthroughSqlRepository(probe.context.paths.player_db).ensure_profile(user_id)


def _projection(probe, user_id="900001"):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "stone": probe.rows(
            game,
            "SELECT stone FROM user_xiuxian WHERE user_id=?",
            (user_id,),
        ),
        "profile": probe.rows(
            player,
            "SELECT tianti_level,tianti_hp FROM tianti_info WHERE user_id=?",
            (user_id,),
        ),
        "receipts": probe.rows(
            game,
            "SELECT operation_id,user_id,requested_stone,stone_cost,hp_gain,new_hp "
            "FROM tianti_stone_training_operations WHERE user_id=? ORDER BY operation_id",
            (user_id,),
        ),
    }


def _recovery_case(
    case,
    *,
    key,
    write,
    trigger_sql,
    rejection,
    rejection_text,
    subject,
    trigger_database="game",
):
    @case(
        key,
        "灵石炼体",
        "合法金额、单一写入点故障、同消息恢复/重放/改参",
        f"隔离数据库安装 {write} 触发器拒绝或改写",
        f"具体 {rejection}、跨库回滚；解除故障后仅执行一次并可重放",
        group="tianti-stone-parameters",
        outcome="recovery",
    )
    async def run(probe):
        user_id = "900001"
        game = probe.context.paths.game_db
        probe.player(stone=100_000)
        _ensure_profile(probe, user_id)
        before = _projection(probe, user_id)
        number = 979_910 + len(probe.calls)
        operation_id = f"tianti-stone:{number}:{user_id}"
        trigger_path = probe.context.paths.player_db if trigger_database == "player" else game
        probe.seed(trigger_path, trigger_sql)

        failed = await probe.command(
            "灵石炼体", "灵石炼体 1000", number=number
        )
        after_failure = _projection(probe, user_id)
        ledger = probe.rows(
            game,
            "SELECT status,result_json FROM operation_ledger "
            "WHERE operation_id=? AND action='tianti.train'",
            (operation_id,),
        )
        probe.evidence.update(
            failed=failed,
            before=before,
            after_failure=after_failure,
            ledger=ledger,
        )
        assert rejection_text in failed and "已撤销" in failed, failed
        assert after_failure == before, (before, after_failure, failed)
        assert ledger and ledger[0][0] == "failed", ledger
        failure = json.loads(ledger[0][1])
        assert failure["code"] == rejection, failure
        assert failure["data"] == {"reason": rejection, "subject": subject}, failure

        trigger_name = trigger_sql.split("CREATE TRIGGER ", 1)[1].split()[0]
        probe.clear_cooldowns()
        recovered = await probe.command(
            "灵石炼体", "灵石炼体 1000", number=number
        )
        after_recovery = _projection(probe, user_id)
        assert "灵石炼体完成" in recovered, recovered
        assert int(before["stone"][0][0]) - int(after_recovery["stone"][0][0]) == 1000
        assert len(after_recovery["receipts"]) == 1, after_recovery

        probe.clear_cooldowns()
        replay = await probe.command(
            "灵石炼体", "灵石炼体 1000", number=number
        )
        assert "已经处理" in replay, replay
        assert _projection(probe, user_id) == after_recovery

        probe.clear_cooldowns()
        conflict = await probe.command(
            "灵石炼体", "灵石炼体 1001", number=number
        )
        assert "该操作号已用于不同内容的请求" in conflict, conflict
        assert _projection(probe, user_id) == after_recovery
        integrity(probe)
        probe.evidence.update(
            recovered=recovered,
            after_recovery=after_recovery,
            replay=replay,
            conflict=conflict,
        )

    return run


