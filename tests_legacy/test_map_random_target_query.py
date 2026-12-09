import asyncio
from collections import Counter
import itertools
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.combat_settlement.application import CombatSettlementApplication
from nonebot_plugin_xiuxian_2.features.combat_settlement.migrations import apply_dao_battle_operations, apply_dao_battle_record
from nonebot_plugin_xiuxian_2.features.map.application import MapApplication
from nonebot_plugin_xiuxian_2.features.map import random_target_query, random_target_repository
from nonebot_plugin_xiuxian_2.features.map.random_target_query import select_random_nearby_target
from nonebot_plugin_xiuxian_2.features.map.random_target_repository import MapRandomTargetSqlQueryRepository
from tests.test_map_named_target_query import POSITION, load_handler, nearby


def repository_for(nearby):
    return MapRandomTargetSqlQueryRepository(nearby[1], nearby[2])


def choose(repository, source=None, **kwargs):
    source = source or SimpleNamespace(randint=Mock(side_effect=lambda low, high: high))
    return asyncio.run(select_random_nearby_target(
        repository, **(POSITION | kwargs), exclude_user_id="me", random_source=source,
    ))


def pairs(repository):
    upper = repository.upper_rowids()
    if upper is None:
        return []
    found, after = [], None
    while rows := repository.page(after, upper, tuple(POSITION.values()), "me"):
        assert len(rows) <= random_target_repository.CANDIDATE_PAGE_SIZE
        assert all(set(row) == {"map_cursor", "profile_cursor"} for row in rows)
        found.extend((row["map_cursor"], row["profile_cursor"]) for row in rows)
        after = found[-1]
    return found


def track_connections(monkeypatch):
    connections = []
    original = DatabaseUnitOfWork.__enter__

    def enter(uow):
        result = original(uow)
        assert uow.read_only
        connections.append(uow.connection)
        return result

    monkeypatch.setattr(DatabaseUnitOfWork, "__enter__", enter)
    return connections


def assert_closed(connections):
    assert connections
    for connection in connections:
        with pytest.raises(mysql_client.ProgrammingError, match="closed"):
            connection.execute("SELECT 1")


@pytest.mark.parametrize("target", (None, {"user_id": "first", "user_name": "target", "power": 20}))
def test_random_handler_awaits_application_and_never_loads_full_list(target):
    env = load_handler("dao_qc", None)
    query = AsyncMock(return_value=target)
    env["map_application"].random_nearby_target = query
    asyncio.run(env["_"]("bot", object(), SimpleNamespace(extract_plain_text=lambda: "")))
    query.assert_awaited_once_with(**POSITION, exclude_user_id="me", random_source=env["runtime_random"])
    env["_get_all_in_same_node"].assert_not_called()
    env["map_application"].nearby_target.assert_not_called()
    if target is None:
        env["dao_battle_application"].settle_dao_battle.assert_not_called()
        assert env["handle_send"].await_args.args[2] == "附近无可切磋道友。"
    else:
        assert env["dao_battle_application"].settle_dao_battle.call_args.kwargs["target_id"] == "first"


@pytest.mark.parametrize("field", ("realm", "heaven", "node_id"))
def test_random_selection_checks_each_position_dimension(nearby, field):
    with DatabaseUnitOfWork(nearby[1]) as uow:
        uow.execute(f"UPDATE map_status SET {field}='other' WHERE user_id='first'")
    assert choose(repository_for(nearby))["user_id"] == "second"


@pytest.mark.parametrize("field", ("realm", "heaven", "node_id"))
@pytest.mark.parametrize("value", (None, "", 0))
def test_invalid_position_never_opens_a_database(field, value):
    repository = Mock()
    assert choose(repository, **{field: value}) is None
    repository.upper_rowids.assert_not_called()


@pytest.mark.parametrize("table", ("map_status", "user_xiuxian"))
def test_empty_table_has_no_boundaries_or_target(nearby, table):
    with DatabaseUnitOfWork(nearby[1 if table == "map_status" else 2]) as uow:
        uow.execute("SELECT 1")
    repository = repository_for(nearby)
    assert repository.upper_rowids() is None
    assert choose(repository) is None


class MemoryStream:
    def __init__(self, count):
        self.count = count
        self.observed = 0

    def upper_rowids(self):
        return 0, self.count

    def page(self, after, upper, position, exclude):
        start = 0 if after is None else after[1]
        return [{"map_cursor": 0, "profile_cursor": n}
                for n in range(start + 1, min(start + 256, self.count) + 1)]

    def candidate(self, cursor, upper, position, exclude):
        self.observed += 1
        return {"user_id": str(cursor[1])}


def test_three_candidate_reservoir_is_exactly_fair():
    counts = Counter()
    for second, third in itertools.product(range(1, 3), range(1, 4)):
        source = SimpleNamespace(randint=Mock(side_effect=[1, second, third]))
        counts[choose(MemoryStream(3), source)["user_id"]] += 1
        assert source.randint.call_args_list == [((1, 1),), ((1, 2),), ((1, 3),)]
    assert counts == {"1": 2, "2": 2, "3": 2}


@pytest.mark.parametrize("mutation", (
    "SELECT 1",
    "UPDATE map_status SET realm='other' WHERE rowid=2",
    "UPDATE map_status SET heaven='other' WHERE rowid=2",
    "UPDATE map_status SET node_id='other' WHERE rowid=2",
    "UPDATE map_status SET user_id='me' WHERE rowid=2",
    "UPDATE map_status SET user_id='second' WHERE rowid=2",
    "SELECT 1",
    "UPDATE user_xiuxian SET user_id='second' WHERE rowid=2",
))
def test_exact_pair_rechecks_eligibility_after_metadata_read(nearby, monkeypatch, mutation):
    repository = repository_for(nearby)
    original = repository.candidate

    def candidate(cursor, upper, position, exclude):
        if cursor == (2, 2):
            database = nearby[2 if "user_xiuxian" in mutation else 1]
            with DatabaseUnitOfWork(database) as uow:
                uow.execute(mutation)
        return original(cursor, upper, position, exclude)

    monkeypatch.setattr(repository, "candidate", candidate)
    source = SimpleNamespace(randint=Mock(return_value=1))
    assert choose(repository, source)["user_id"] == "second"
    assert source.randint.call_args_list == [((1, 1),)]


@pytest.mark.parametrize("missing", ("player", "game", "both"))
def test_missing_database_is_not_created(tmp_path, missing):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    if missing != "player" and missing != "both":
        with mysql_client.connect(player) as connection:
            connection.execute("SELECT 1")
    if missing != "game" and missing != "both":
        with mysql_client.connect(game) as connection:
            connection.execute("SELECT 1")
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert choose(MapRandomTargetSqlQueryRepository(player, game)) is None
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


@pytest.mark.parametrize("table,column", (
    ("map_status", None), ("user_xiuxian", None),
    ("map_status", "user_id"), ("map_status", "realm"), ("map_status", "heaven"), ("map_status", "node_id"),
    ("user_xiuxian", "user_id"), ("user_xiuxian", "user_name"), ("user_xiuxian", "level"), ("user_xiuxian", "power"),
))
def test_missing_schema_fails_closed_without_repair(nearby, monkeypatch, table, column):
    path = nearby[1 if table == "map_status" else 2]
    with DatabaseUnitOfWork(path) as uow:
        if column is None:
            uow.execute("SELECT 1")
        else:
            uow.execute(f"ALTER TABLE {table} RENAME COLUMN {column} TO absent")
    connections = track_connections(monkeypatch)
    assert choose(repository_for(nearby)) is None
    assert_closed(connections)


@pytest.mark.parametrize("stage", ("boundary", "attach", "page", "candidate"))
def test_read_failure_closes_connections_and_discards_partial_sample(nearby, monkeypatch, stage):
    connections = track_connections(monkeypatch)
    original = DatabaseUnitOfWork.execute
    counts = Counter()
    monkeypatch.setattr(random_target_repository, "CANDIDATE_PAGE_SIZE", 1)

    def execute(uow, sql, params=()):
        kind = ("attach" if sql.startswith("ATTACH") else "boundary" if "MAX(rowid)" in sql
                else "page" if sql.startswith("SELECT map.rowid")
                else "candidate" if sql.startswith("SELECT map.user_id") else "other")
        counts[kind] += 1
        trigger = 1 if stage == "boundary" else 4 if stage == "attach" else 2
        if kind == stage and counts[kind] == trigger:
            raise mysql_client.OperationalError("injected read failure")
        return original(uow, sql, params)

    monkeypatch.setattr(DatabaseUnitOfWork, "execute", execute)
    source = SimpleNamespace(randint=Mock(return_value=1))
    assert choose(repository_for(nearby), source) is None
    assert_closed(connections)
    if stage != "boundary":
        source.randint.assert_called_once_with(1, 1)


@pytest.mark.parametrize("bad", (
    {"map_cursor": 5, "profile_cursor": 3}, {"map_cursor": 3, "profile_cursor": 4},
    {"map_cursor": 2, "profile_cursor": 2}, {"map_cursor": 1, "profile_cursor": 3},
    {"map_cursor": "invalid", "profile_cursor": 3}, {},
))
def test_invalid_cursor_discards_partial_sample(nearby, monkeypatch, bad):
    repository = repository_for(nearby)
    monkeypatch.setattr(repository, "page", Mock(return_value=[{"map_cursor": 2, "profile_cursor": 2}, bad]))
    assert choose(repository) is None


def test_oversized_page_fails_closed():
    repository = Mock(upper_rowids=Mock(return_value=(1, 1)), page=Mock(return_value=[{}] * 257))
    assert choose(repository) is None
    repository.candidate.assert_not_called()


def test_yields_every_32_raw_rows_and_at_page_end_including_ineligible(monkeypatch):
    repository = MemoryStream(300)
    original = repository.candidate
    yields = []

    def candidate(*args):
        original(*args)
        return None

    async def sleep(delay):
        assert delay == 0
        yields.append(repository.observed)

    monkeypatch.setattr(repository, "candidate", candidate)
    monkeypatch.setattr(random_target_query.asyncio, "sleep", sleep)
    source = SimpleNamespace(randint=Mock())
    assert choose(repository, source) is None
    assert yields == [32, 64, 96, 128, 160, 192, 224, 256, 256, 288, 300]
    source.randint.assert_not_called()


@pytest.mark.parametrize("cancel", (False, True))
def test_all_connections_close_before_yield_and_cancellation_propagates(nearby, monkeypatch, cancel):
    connections = track_connections(monkeypatch)
    yielded = []

    async def sleep(delay):
        assert_closed(connections)
        yielded.append(delay)
        if cancel:
            raise asyncio.CancelledError()

    monkeypatch.setattr(random_target_query.asyncio, "sleep", sleep)
    if cancel:
        with pytest.raises(asyncio.CancelledError):
            choose(repository_for(nearby))
    else:
        assert choose(repository_for(nearby))["user_id"] == "first"
    assert yielded == [0]
    assert_closed(connections)


@pytest.mark.parametrize("drift", (False, True))
def test_random_handler_real_selection_settlement_replay_and_position_recheck(nearby, drift):
    _, player, game = nearby
    with DatabaseUnitOfWork(player) as uow:
        apply_platform_schema(uow)
        apply_dao_battle_operations(uow)
        apply_dao_battle_record(uow)
    env = load_handler("dao_qc", None)
    application = MapApplication(game, player)
    env["map_application"] = application
    env["runtime_random"].randint = Mock(side_effect=lambda low, high: high)
    env["dao_battle_application"] = CombatSettlementApplication(game, player)
    if drift:
        query = application.random_nearby_target

        async def moved(**kwargs):
            result = await query(**kwargs)
            with DatabaseUnitOfWork(player) as uow:
                uow.execute("UPDATE map_status SET node_id='elsewhere' WHERE user_id='first'")
            return result

        application.random_nearby_target = moved
    arguments = ("bot", object(), SimpleNamespace(extract_plain_text=lambda: ""))
    asyncio.run(env["_"](*arguments))
    if not drift:
        asyncio.run(env["_"](*arguments))
    with DatabaseUnitOfWork(player, read_only=True) as uow:
        records = uow.query_all("SELECT user_id,total FROM dao_record ORDER BY user_id")
        operations = uow.query_one("SELECT COUNT(*) AS count FROM map_dao_battle_operations")
    if drift:
        assert not records and operations["count"] == 0
        assert env["handle_send"].await_args.args[2] == "对方已离开当前节点，论道未结算。"
    else:
        assert records == [{"user_id": "first", "total": 1}, {"user_id": "me", "total": 1}]
        assert operations["count"] == 1
