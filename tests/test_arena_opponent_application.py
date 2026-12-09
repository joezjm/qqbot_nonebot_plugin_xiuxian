from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import random
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from nonebot_plugin_xiuxian_2.features.arena.opponent_application import ArenaOpponentApplication
from nonebot_plugin_xiuxian_2.features.arena.opponent_repository import ArenaOpponentRepository


class Clock:
    def __init__(self):
        self.current = datetime(2026, 10, 7, tzinfo=timezone.utc)

    def now(self):
        return self.current


@pytest.fixture
def runtime(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with mysql_client.connect(game) as connection:
        connection.executemany("INSERT INTO user_xiuxian VALUES (?,?)", [
            (uid, f"name-{uid}") for uid in ("self", "near1", "near2", "far", "bad")
        ])
    with mysql_client.connect(player) as connection:
        connection.executemany("INSERT INTO arena VALUES (?,?)", [
            ("self", 1000), ("near1", 900), ("near2", 1200), ("far", 1800),
            ("ghost", 1001), ("bad", "invalid-score"),
        ])
    clock = Clock()
    repository = ArenaOpponentRepository(game, player, clock=clock, capacity=2)
    state = SimpleNamespace(get=Mock(return_value={"score": 1000}))
    application = ArenaOpponentApplication(repository, state)
    return SimpleNamespace(game=game, player=player, repository=repository,
                           application=application, state=state, clock=clock)


