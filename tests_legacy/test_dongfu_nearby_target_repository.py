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
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO map_status(user_id,realm,heaven,node_id) VALUES (?,?,?,?)",
            [("me", "realm", "heaven", "node"), ("first", "realm", "heaven", "node"),
             ("second", "realm", "heaven", "node"), ("missing", "realm", "heaven", "node")],
        )
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO user_xiuxian(user_id,user_name) VALUES (?,?)",
            [("me", "my-name"), ("first", "target"), ("second", "target")],
        )
    return DongfuNearbyTargetSqlQueryRepository(game, player), player, game


def test_same_name_selects_first_map_row_without_dongfu_eligibility_filter(nearby):
    repository, _, _ = nearby
    assert repository.get("me", "target") == {"user_id": "first", "user_name": "target"}
    assert repository.get("me", "my-name") == {"user_id": "me", "user_name": "my-name"}


@pytest.mark.parametrize("field", ("realm", "heaven", "node_id"))
def test_all_position_dimensions_must_match(nearby, field):
    repository, player, _ = nearby
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(f"UPDATE map_status SET {field}='elsewhere' WHERE user_id='first'")
    assert repository.get("me", "target")["user_id"] == "second"


@pytest.mark.parametrize("field", ("realm", "heaven", "node_id"))
@pytest.mark.parametrize("value", (None, ""))
def test_incomplete_actor_position_has_no_target(nearby, field, value):
    repository, player, _ = nearby
    with DatabaseUnitOfWork(player) as uow:
        uow.execute(f"UPDATE map_status SET {field}=? WHERE user_id='me'", (value,))
    assert repository.get("me", "target") is None


@pytest.mark.parametrize("value", (0, "0", "null", "false", "[]"))
def test_legacy_decoded_false_position_has_no_target(nearby, value):
    repository, player, _ = nearby
    with DatabaseUnitOfWork(player) as uow:
        uow.execute("UPDATE map_status SET realm=?", (value,))
    assert repository.get("me", "target") is None


@pytest.mark.parametrize("user_id,user_name", (("", "target"), ("absent", "target"), ("me", ""), ("me", "absent")))
def test_empty_or_missing_actor_and_name_return_none(nearby, user_id, user_name):
    repository, _, _ = nearby
    assert repository.get(user_id, user_name) is None


@pytest.mark.parametrize("missing", ("game", "player", "both"))
def test_missing_databases_are_not_created(tmp_path, missing):
    player, game = tmp_path / "player.db", tmp_path / "game.db"
    for label, path in (("game", game), ("player", player)):
        if missing not in (label, "both"):
            with DatabaseUnitOfWork(path):
                pass
    before = set(tmp_path.iterdir())
    assert DongfuNearbyTargetSqlQueryRepository(game, player).get("me", "target") is None
    assert set(tmp_path.iterdir()) == before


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
