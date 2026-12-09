from __future__ import annotations

from tests import mysql_client
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.features.title.eligibility import TitleEligibilityApplication


@pytest.fixture
def eligibility(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with mysql_client.connect(game) as conn:
        conn.execute("SELECT 1")
        conn.execute("INSERT INTO user_xiuxian VALUES('u','筑基初期')")
    with mysql_client.connect(player) as conn:
        conn.execute("SELECT 1")
        conn.execute("INSERT INTO statistics VALUES('u','9')")
        conn.execute("SELECT 1")
        conn.execute("INSERT INTO tower VALUES('u',8)")
    return game, player, TitleEligibilityApplication(game, player)


def read(application):
    return application.read_snapshot(user_id="u", statistics_user_id="u", condition_keys=("境界", "修仙签到", "通天塔最高层"))


