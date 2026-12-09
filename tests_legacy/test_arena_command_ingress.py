from __future__ import annotations

import __future__
import ast
import asyncio
import json
import re
from tests import mysql_client
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.core.errors import ConflictError, DomainError
from nonebot_plugin_xiuxian_2.features.arena.application import ArenaApplication
from nonebot_plugin_xiuxian_2.features.arena.migrations import (
    apply_arena_purchase,
    apply_arena_purchase_receipt,
    apply_arena_settlement,
    apply_arena_state,
)
from nonebot_plugin_xiuxian_2.features.arena.opponent_application import ArenaOpponentApplication
from nonebot_plugin_xiuxian_2.features.arena.opponent_repository import ArenaOpponentRepository
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.features.info.profile_application import PlayerProfileApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


PACKAGE = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
FACADE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/presentation/arena_commands.py'
RESULTS = PACKAGE / "compatibility/legacy_arena_transactions.py"
NOW = datetime(2026, 10, 7, 12, tzinfo=timezone.utc)
SUCCESS = "\u6210\u529f\u5151\u6362"
CONSOLATION = "\u5b89\u6170\u79ef\u5206"
VICTORY = "\u6311\u6218\u80dc\u5229"


def _load(path, namespace, names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
             and node.name in names]
    assert {node.name for node in nodes} == set(names)
    for node in nodes:
        if not isinstance(node, ast.ClassDef):
            node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


def _query(path, sql, parameters=()):
    with mysql_client.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True) as connection:
        return connection.execute(sql, parameters).fetchall()


def _context(tmp_path, *, opponent=False, purchase_migrated=True):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    clock = SimpleNamespace(now=lambda: NOW)
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('u','challenger',50,40,8)")
        if opponent:
            uow.execute("INSERT INTO user_xiuxian VALUES('v','opponent',60,45,9)")
        OperationLedger().ensure_schema(uow)
        apply_arena_purchase(uow)
        if purchase_migrated:
            apply_arena_purchase_receipt(uow)
        apply_arena_settlement(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_arena_state(uow)
    state = ArenaStateApplication(player, clock=clock)
    state.get("u")
    if opponent:
        state.get("v")
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("UPDATE arena SET honor_points=100,weekly_purchases=? WHERE user_id='u'",
                    (json.dumps({"_last_reset": NOW.date().isoformat(), "1": 1}),))
        if opponent:
            uow.execute("UPDATE arena SET score=1100 WHERE user_id='v'")
    repository = ArenaChallengePurchaseSqlRepository(game, player, clock=clock)
    application = ArenaApplication(game, player, repository=repository, clock=clock)
    candidates = ArenaOpponentRepository(game, player, clock=clock)
    opponents = ArenaOpponentApplication(candidates, state)
    return SimpleNamespace(
        game=game, player=player, clock=clock, state=state, repository=repository,
        application=application, candidates=candidates, opponents=opponents,
        profiles=PlayerProfileApplication(game),
    )


class _Finished(Exception):
    pass


def _handlers(context):
    messages, battle_messages = [], []
    fight = Mock(return_value=(
        ["battle transcript"], 0,
        [{"challenger": {"user_id": "u", "hp": 11, "mp": 12}},
         {"opponent": {"user_id": "v", "hp": 21, "mp": 22}}],
    ))
    catalog = Mock()
    catalog.get_data_by_item_id.return_value = {"name": "test-item", "type": "test-type"}
    shop = SimpleNamespace(config={"\u5546\u5e97\u5546\u54c1": {
        "1": {"cost": 10, "weekly_limit": 5, "required_rank": "\u9752\u94dc"},
    }})

    async def assign_bot(**kwargs):
        return kwargs["bot"], None

    async def send(bot, event, message, **kwargs):
        messages.append(message)

    async def send_battle(bot, event, transcript):
        battle_messages.append((transcript, _query(context.player,
            "SELECT score,daily_challenges_used FROM arena WHERE user_id='u'")))

    async def finish():
        raise _Finished

    result_types = _load(RESULTS, {"__name__": __name__, "dataclass": dataclass}, {
        "ArenaPurchaseResult", "ArenaChallengeSettlementResult",
    })
    namespace = _load(FACADE, {
        **result_types, "re": re, "ConflictError": ConflictError, "DomainError": DomainError, "logger": Mock(),
        "CommandArg": lambda: None, "assign_bot": assign_bot, "handle_send": send,
        "send_msg_handler": send_battle, "arena_application": context.application,
        "arena_opponent_application": context.opponents, "arena_profile_application": context.profiles,
        "arena_state_application": context.state, "runtime_clock": context.clock,
        "arena_ids": SimpleNamespace(new_id=Mock(side_effect=AssertionError("event identity required"))),
        "check_user": lambda event: (True, {"user_id": "u", "user_name": "challenger"}, ""),
        "arena_challenge": SimpleNamespace(finish=finish), "arena_buy": SimpleNamespace(finish=finish),
        "items": catalog, "arena_shop_data": shop, "XiuConfig": lambda: SimpleNamespace(max_goods_num=99),
        "arena_limit": SimpleNamespace(daily_challenges=10, win_points=20, lose_points=10, no_match_points=10),
        "ARENA_CHALLENGE_STAMINA_COST": 0, "_arena_fight": fight,
        "_sql_message": Mock(side_effect=AssertionError("legacy profile reader")),
        "_player_data_manager": Mock(side_effect=AssertionError("legacy state reader")),
    }, {
        "arena_buy_", "arena_challenge_", "_arena_purchase_result", "_arena_purchase_message",
        "_arena_settlement_result", "_arena_challenge_result_message", "_arena_final_vitals",
        "check_rank_requirement", "find_arena_opponent", "set_arena_opponent_cache",
        "get_arena_opponent_cache", "clear_arena_opponent_cache",
    })
    from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import result_failure, report_exception

    namespace.update(result_failure=result_failure, report_exception=report_exception)

    def run(handler, text="", *, event_id="event"):
        messages.clear()
        event = SimpleNamespace(message_id=event_id, get_user_id=lambda: "u")
        args = SimpleNamespace(extract_plain_text=lambda: text)
        try:
            asyncio.run(namespace[handler](SimpleNamespace(self_id="bot"), event, args))
        except _Finished:
            pass
        assert len(messages) == 1
        return messages[0]

    return SimpleNamespace(run=run, namespace=namespace, fight=fight, catalog=catalog,
                           shop=shop, battle_messages=battle_messages)


def _purchase_state(context):
    honor, weekly = _query(context.player, "SELECT honor_points,weekly_purchases FROM arena WHERE user_id='u'")[0]
    return honor, json.loads(weekly), _query(context.game, "SELECT goods_id,goods_num,bind_num FROM back ORDER BY goods_id")


def _battle_state(context):
    return (
        _query(context.player, "SELECT user_id,score,total_wins,total_losses,daily_challenges_used FROM arena ORDER BY user_id"),
        _query(context.game, "SELECT user_id,hp,mp,user_stamina FROM user_xiuxian ORDER BY user_id"),
    )


def test_purchase_reason_reply_keeps_onebot_qq_markdown_and_send_failure_contracts():
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils

    async def run_contracts():
        for onebot, markdown, send_fails in ((True, True, False), (False, False, False), (False, True, False), (False, True, True)):
            bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: "OneBot V11" if onebot else "QQ"))
            config = SimpleNamespace(markdown_status=markdown, markdown_id="", markdown_id2="", markdown_button_status=False, at_sender=False, message_optimization=False, img=False)
            plain = AsyncMock()
            markdown_send = AsyncMock(side_effect=RuntimeError("isolated arena purchase delivery failure") if send_fails else None)
            with (
                patch.object(utils, "XiuConfig", return_value=config),
                patch.object(utils, "get_chat_scene", return_value="group"),
                patch.object(utils, "is_group_event", return_value=True),
                patch.object(utils, "get_real_id_async", new=AsyncMock(return_value="")),
                patch.object(utils, "_send_event_message", plain),
                patch.object(utils, "_send_markdown_or_keyboard", markdown_send),
            ):
                await utils.handle_send(bot, SimpleNamespace(get_user_id=lambda: "u"), "竞技场兑换回执保存失败", md_type="竞技场", k1="竞技场", v1="竞技场查看")
            if onebot or not markdown or send_fails:
                plain.assert_awaited_once()
                assert plain.call_args.kwargs["message"] == "竞技场兑换回执保存失败"
            else:
                markdown_send.assert_awaited_once()

    asyncio.run(run_contracts())


@pytest.mark.parametrize("changed", ["1 4", "2 99"])
def test_purchase_reused_event_with_changed_original_quantity_or_item_is_conflict(tmp_path, changed):
    context = _context(tmp_path)
    handlers = _handlers(context)
    assert SUCCESS in handlers.run("arena_buy_", "1 99", event_id="conflict")
    before = _purchase_state(context)
    with patch.object(context.opponents, "state", side_effect=AssertionError("conflict must precede state")):
        message = handlers.run("arena_buy_", changed, event_id="conflict")
    assert SUCCESS not in message
    assert message == "竞技场兑换：该操作号已用于不同内容的请求，请发送一条新命令。"
    assert _purchase_state(context) == before
    assert _query(context.game, "SELECT COUNT(*) FROM arena_purchase_operations") == [(1,)]


def test_purchase_receipt_migration_is_additive_and_game_only():
    migrations = build_migrations()
    registered = [migration for migration in migrations if migration.version == "arena.010"]
    assert len(registered) == 1
    for key in ("game_db", "player_db", "impart_db", "trade_db"):
        versions = {migration.version for migration in migrations_for_database(migrations, key)}
        assert ("arena.010" in versions) is (key == "game_db")
