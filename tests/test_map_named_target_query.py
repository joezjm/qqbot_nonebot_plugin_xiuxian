import __future__
import ast
import asyncio
from pathlib import Path
import shutil
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.combat_settlement.application import CombatSettlementApplication
from nonebot_plugin_xiuxian_2.features.combat_settlement.migrations import apply_dao_battle_operations, apply_dao_battle_record
from nonebot_plugin_xiuxian_2.features.map.application import MapApplication
from nonebot_plugin_xiuxian_2.features.map.repository import MapNearbyPlayersSqlQueryRepository


POSITION = {"realm": "realm", "heaven": "heaven", "node_id": "node"}


@pytest.fixture
def nearby(tmp_path):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("DELETE FROM user_xiuxian WHERE user_id<>'me'")
        uow.executemany(
            "INSERT INTO map_status VALUES (?,'realm','heaven','node')",
            [("me",), ("first",), ("second",), ("missing",)],
        )
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("DELETE FROM user_xiuxian WHERE user_id<>'me'")
        uow.executemany(
            "INSERT INTO user_xiuxian(user_id,user_name,level,power) VALUES (?,?,?,?)",
            [("me", "my-name", "actor-level", 10), ("first", "target", "first-level", 20),
             ("second", "target", "second-level", 30)],
        )
    return MapNearbyPlayersSqlQueryRepository(player, game), player, game


def find(repository, name="target", **kwargs):
    return repository.find(**POSITION, user_name=name, **kwargs)


@pytest.mark.parametrize("name", (None, ""))
def test_empty_requested_name_does_not_open_database(tmp_path, name):
    repository = MapNearbyPlayersSqlQueryRepository(tmp_path / "player.db", tmp_path / "game.db")
    result = find(repository, name)
    assert result.target is None and not result.has_candidates
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("missing", ("game", "player", "both"))
def test_missing_databases_are_not_created(tmp_path, missing):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    for label, path in (("game", game), ("player", player)):
        if missing not in (label, "both"):
            with mysql_client.connect(path):
                pass
    before = set(tmp_path.iterdir())
    result = find(MapNearbyPlayersSqlQueryRepository(player, game))
    assert result.target is None and not result.has_candidates
    assert set(tmp_path.iterdir()) == before


def test_strict_named_query_reports_missing_database_without_creating_it(tmp_path):
    from nonebot_plugin_xiuxian_2.core.errors import DomainError

    repository = MapNearbyPlayersSqlQueryRepository(tmp_path / "player.db", tmp_path / "game.db")
    with pytest.raises(DomainError) as failure:
        repository.find(**POSITION, user_name="target", raise_on_error=True)
    assert failure.value.details == {
        "reason": "map_nearby_target_read_failed",
        "subject": "nearby_target",
    }
    assert not list(tmp_path.iterdir())


def load_handler(command, result):
    source = (((Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2")) / 'features/map/presentation/map_commands.py').read_text(encoding="utf-8")
    function = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.AsyncFunctionDef) and any(
            isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
            and isinstance(decorator.func.value, ast.Name) and decorator.func.value.id == command
            for decorator in node.decorator_list
        )
    )
    function.decorator_list = []
    application = SimpleNamespace(nearby_target=Mock(return_value=result))
    battle = SimpleNamespace(
        settle_dao_battle=Mock(return_value=SimpleNamespace(ok=True)),
        replay_dao_battle=Mock(return_value=None),
        get_dao_record=Mock(return_value={"total": 1, "win": 1, "lose": 0}),
    )
    user = {"user_id": "me", "user_name": "my-name", "power": 10}
    handle_send = AsyncMock()

    async def send_dao_battle_outcome(bot, event, outcome):
        message = getattr(outcome, "message", "")
        if not outcome.ok and (outcome.data or {}).get("reason") != "position_changed":
            from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import result_failure

            message = result_failure("论道切磋", outcome)
        await handle_send(bot, event, message)

    environment = dict(
        asyncio=asyncio, CommandArg=lambda: None, assign_bot=AsyncMock(return_value=("bot", None)),
        check_user=Mock(return_value=(True, user, "")), _load_map_data=Mock(return_value={}),
        _get_player_map_status=Mock(return_value=POSITION), map_application=application,
        _get_all_in_same_node=Mock(side_effect=AssertionError("named command must not read a list")),
        handle_send=handle_send, _send_dao_battle_outcome=send_dao_battle_outcome,
        dao_battle_application=battle,
        _map_operation_id=Mock(return_value="operation"), runtime_random=SimpleNamespace(random=Mock(return_value=0)),
    )
    exec(compile(ast.Module(body=[function], type_ignores=[]), "map-handler", "exec", flags=__future__.annotations.compiler_flag), environment)
    return environment


@pytest.mark.parametrize("command,exclude", (("dao_qc", "me"), ("dao_view", None)))
def test_named_handlers_call_query_not_list_and_keep_settlement_boundary(command, exclude):
    target = {"user_id": "first", "user_name": "target", "power": 20}
    env = load_handler(command, SimpleNamespace(target=target, has_candidates=True))
    asyncio.run(env["_"]("bot", object(), SimpleNamespace(extract_plain_text=lambda: "target")))
    query_args = {"raise_on_error": True} if command == "dao_view" else {}
    env["map_application"].nearby_target.assert_called_once_with(
        **POSITION, user_name="target", exclude_user_id=exclude, **query_args
    )
    env["_get_all_in_same_node"].assert_not_called()
    battle = env["dao_battle_application"]
    if command == "dao_qc":
        request = battle.settle_dao_battle.call_args.kwargs
        assert request["target_id"] == "first" and request["challenger_id"] == "me"
        assert request["expected_position"] is POSITION and request["operation_id"] == "operation"
    else:
        battle.get_dao_record.assert_called_once_with("first")


@pytest.mark.parametrize("has_candidates", (False, True))
def test_named_battle_retains_empty_vs_missing_name_messages(has_candidates):
    env = load_handler("dao_qc", SimpleNamespace(target=None, has_candidates=has_candidates))
    asyncio.run(env["_"]("bot", object(), SimpleNamespace(extract_plain_text=lambda: "absent")))
    message = env["handle_send"].await_args.args[2]
    assert message == ("附近未找到道友【absent】" if has_candidates else "附近无可切磋道友。")
    env["dao_battle_application"].settle_dao_battle.assert_not_called()


def test_record_lookup_without_name_does_not_query_nearby():
    env = load_handler("dao_view", None)
    asyncio.run(env["_"]("bot", object(), SimpleNamespace(extract_plain_text=lambda: "")))
    env["map_application"].nearby_target.assert_not_called()
    env["_get_all_in_same_node"].assert_not_called()
    env["dao_battle_application"].get_dao_record.assert_called_once_with("me")


def test_record_missing_name_does_not_read_record():
    env = load_handler("dao_view", SimpleNamespace(target=None, has_candidates=False))
    asyncio.run(env["_"]("bot", object(), SimpleNamespace(extract_plain_text=lambda: "absent")))
    env["dao_battle_application"].get_dao_record.assert_not_called()
    assert env["handle_send"].await_args.args[2] == "附近未找到道友【absent】"


def test_nearby_display_does_not_use_named_target_query():
    target = {"user_id": "first", "user_name": "target", "level": "level", "power": 20}
    env = load_handler("nearby_users_cmd", None)
    env["map_application"].nearby_display = AsyncMock(return_value=[target])
    asyncio.run(env["_"]("bot", object()))
    env["map_application"].nearby_target.assert_not_called()
    env["_get_all_in_same_node"].assert_not_called()
    env["map_application"].nearby_display.assert_awaited_once()


