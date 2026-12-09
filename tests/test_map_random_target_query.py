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
@pytest.mark.parametrize("value", (None, "", 0))
def test_invalid_position_never_opens_a_database(field, value):
    repository = Mock()
    assert choose(repository, **{field: value}) is None
    repository.upper_rowids.assert_not_called()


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


