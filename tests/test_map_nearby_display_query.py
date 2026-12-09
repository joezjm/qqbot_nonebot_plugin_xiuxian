import asyncio
from collections import Counter
import itertools
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.map.application import MapApplication
from nonebot_plugin_xiuxian_2.features.map import nearby_display_query
from nonebot_plugin_xiuxian_2.features.map.nearby_display_query import select_nearby_display
from nonebot_plugin_xiuxian_2.features.map.nearby_display_repository import MapNearbyDisplaySqlQueryRepository
from tests.test_map_named_target_query import POSITION, load_handler, nearby
from tests.test_map_random_target_query import assert_closed, track_connections


def repository_for(nearby):
    return MapNearbyDisplaySqlQueryRepository(nearby[1], nearby[2])


def display(repository, source=None, **kwargs):
    source = source or SimpleNamespace(
        randint=Mock(side_effect=lambda low, high: high),
        sample=Mock(side_effect=lambda items, count: list(reversed(items))),
    )
    return asyncio.run(select_nearby_display(
        repository, **(POSITION | kwargs), exclude_user_id="me", random_source=source,
    ))


def metadata(repository):
    upper = repository.upper_rowids()
    if upper is None:
        return []
    found, after = [], None
    while rows := repository.page(after, upper, tuple(POSITION.values()), "me"):
        assert len(rows) == 1
        assert set(rows[0]) == {"user_cursor", "map_cursor", "profile_cursor"}
        found.extend(rows)
        after = rows[-1]["user_cursor"]
    return found


def add_users(nearby, count):
    ids = [f"u{number:03d}" for number in range(count)]
    with DatabaseUnitOfWork(nearby[1]) as uow:
        uow.executemany("INSERT INTO map_status VALUES (?,'realm','heaven','node')", [(uid,) for uid in ids])
    with DatabaseUnitOfWork(nearby[2]) as uow:
        uow.executemany("INSERT INTO user_xiuxian VALUES (?,?,'level',1)", [(uid, uid) for uid in ids])
    return ids


@pytest.mark.parametrize("users", ([], [{"user_id": "first", "user_name": "target", "level": "level"}]))
def test_display_handler_awaits_bounded_application_and_preserves_messages(users):
    env = load_handler("nearby_users_cmd", None)
    query = AsyncMock(return_value=users)
    env["map_application"].nearby_display = query
    asyncio.run(env["_"]("bot", object()))
    query.assert_awaited_once_with(**POSITION, exclude_user_id="me", random_source=env["runtime_random"],
                                   raise_on_error=True)
    env["_get_all_in_same_node"].assert_not_called()
    assert env["handle_send"].await_args.args[2] == (
        "【附近道友】\n- target（level）" if users else "附近暂无其他道友。"
    )


def test_nearby_command_preserves_reply_without_nested_event_loop():
    env = load_handler("nearby_users_cmd", None)
    user = {"user_id": "me", "user_name": "my-name", "power": 10}

    def check_user(event):
        return True, user, ""

    def load_map_data():
        return {}

    def get_map_status(user_id, map_data):
        return POSITION

    async def nearby_display(**kwargs):
        assert kwargs == POSITION | {"exclude_user_id": "me", "random_source": env["runtime_random"],
                                    "raise_on_error": True}
        return [{"user_id": "first", "user_name": "target", "level": "level"}]

    env["check_user"] = check_user
    env["_load_map_data"] = load_map_data
    env["_get_player_map_status"] = get_map_status
    env["map_application"].nearby_display = nearby_display

    asyncio.run(env["_"]("bot", object()))

    assert env["handle_send"].await_args.args[2] == "【附近道友】\n- target（level）"


@pytest.mark.parametrize("field", ("realm", "heaven", "node_id"))
@pytest.mark.parametrize("value", (None, "", 0))
def test_incomplete_position_does_not_open_a_database(field, value):
    repository = Mock()
    assert display(repository, **{field: value}) == []
    repository.upper_rowids.assert_not_called()


class MemoryDisplay:
    def __init__(self, count):
        self.count = count
        self.observed = 0

    def upper_rowids(self):
        return self.count, self.count

    def page(self, after, upper, position, exclude):
        number = 1 if after is None else int(after) + 1
        if number > self.count:
            return []
        return [{"user_cursor": f"{number:04d}", "map_cursor": number, "profile_cursor": number}]

    def candidate(self, cursor, upper, position, exclude, *, expected_user_id):
        self.observed += 1
        return {"user_id": expected_user_id}


def test_ten_of_twelve_reservoir_subsets_are_exactly_uniform():
    subsets = Counter()
    for eleventh, twelfth in itertools.product(range(1, 12), range(1, 13)):
        source = SimpleNamespace(randint=Mock(side_effect=[eleventh, twelfth]),
                                 sample=Mock(side_effect=lambda items, count: list(items)))
        result = display(MemoryDisplay(12), source)
        subsets[tuple(sorted(user["user_id"] for user in result))] += 1
    assert len(subsets) == 66
    assert set(subsets.values()) == {2}


@pytest.mark.parametrize("count", (0, 1, 10, 11, 500))
def test_retained_sample_and_shuffle_input_never_exceed_ten(count):
    sizes = []

    def sample(items, size):
        sizes.append((len(items), size))
        return list(items)

    source = SimpleNamespace(randint=Mock(return_value=1), sample=Mock(side_effect=sample))
    result = display(MemoryDisplay(count), source)
    assert len(result) == min(count, 10)
    assert len({user["user_id"] for user in result}) == len(result)
    assert sizes == ([(10, 10)] if count > 10 else [])
    assert source.randint.call_count == max(count - 10, 0)


@pytest.mark.parametrize("missing", ("player", "game", "both"))
def test_missing_databases_fail_closed_without_creating_any_files(tmp_path, missing):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    if missing not in ("player", "both"):
        with mysql_client.connect(player) as connection:
            connection.execute("SELECT 1")
    if missing not in ("game", "both"):
        with mysql_client.connect(game) as connection:
            connection.execute("SELECT 1")
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert display(MapNearbyDisplaySqlQueryRepository(player, game)) == []
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


def test_oversized_page_or_mismatched_candidate_identity_fails_closed(monkeypatch):
    repository = MemoryDisplay(2)
    monkeypatch.setattr(repository, "page", Mock(return_value=[{}, {}]))
    assert display(repository) == []
    repository = MemoryDisplay(2)
    monkeypatch.setattr(repository, "candidate", Mock(return_value={"user_id": "wrong"}))
    assert display(repository) == []


def test_each_one_id_page_yields_even_when_candidate_is_ineligible(monkeypatch):
    repository = MemoryDisplay(40)
    original = repository.candidate
    yields = []

    def candidate(*args, **kwargs):
        original(*args, **kwargs)
        return None

    async def sleep(delay):
        assert delay == 0
        yields.append(repository.observed)

    monkeypatch.setattr(repository, "candidate", candidate)
    monkeypatch.setattr(nearby_display_query.asyncio, "sleep", sleep)
    assert display(repository) == []
    assert yields == list(range(1, 41))


