import json
from tests import mysql_client
import pytest
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
@pytest.fixture
def repository(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with mysql_client.connect(game) as connection:
        pass
    return ArenaChallengePurchaseSqlRepository(game, player)