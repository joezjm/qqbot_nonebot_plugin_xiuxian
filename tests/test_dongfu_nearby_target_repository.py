from pathlib import Path
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
from nonebot_plugin_xiuxian_2.features.dongfu.nearby_target_repository import DongfuNearbyTargetSqlQueryRepository


@pytest.fixture
def nearby(tmp_path):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("DELETE FROM user_xiuxian WHERE user_id='second'")
        uow.executemany(
            "INSERT INTO map_status(user_id,realm,heaven,node_id) VALUES (?,?,?,?)",
            [("me", "realm", "heaven", "node"), ("first", "realm", "heaven", "node"),
             ("second", "realm", "heaven", "node"), ("missing", "realm", "heaven", "node")],
        )
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("DELETE FROM user_xiuxian WHERE user_id='second'")
        uow.executemany(
            "INSERT INTO user_xiuxian(user_id,user_name) VALUES (?,?)",
            [("me", "my-name"), ("first", "target"), ("second", "target")],
        )
    return DongfuNearbyTargetSqlQueryRepository(game, player), player, game


def test_same_name_selects_first_map_row_without_dongfu_eligibility_filter(nearby):
    repository, _, _ = nearby
    assert repository.get("me", "target") == {"user_id": "first", "user_name": "target"}
    assert repository.get("me", "my-name") == {"user_id": "me", "user_name": "my-name"}


def test_application_delegates_to_feature_query(tmp_path):
    target = {"user_id": "first", "user_name": "target"}
    repository = SimpleNamespace(nearby_target=Mock(return_value=target))
    app = DongfuApplication(tmp_path / "unused.db", repository=repository)
    assert app.nearby_target("me", "target") is target
    repository.nearby_target.assert_called_once_with("me", "target")
    assert not list(tmp_path.iterdir())


def test_infiltration_matcher_reads_one_target_then_checks_eligibility():
    source = (((Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2")) / 'features/dongfu/presentation/dongfu_commands.py').read_text(encoding="utf-8")
    handler = source[source.index("@infiltrate_dongfu.handle"):]
    assert "dongfu_application.nearby_target(my_uid, tname)" in handler
    assert "_get_same_node_users" not in source
    assert "nearby_users" not in handler
    selection = handler.index("dongfu_application.nearby_target(")
    assert selection < handler.index("if target_uid == my_uid:") < handler.index("has, td = _has_dongfu(")
