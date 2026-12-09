from __future__ import annotations

from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.base.economy_application import PlayerEconomyApplication


def _create_users(database: Path, *, contribution: bool = True) -> None:
    columns = "user_id TEXT, stone INTEGER, exp INTEGER"
    if contribution:
        columns += ", sect_contribution INTEGER"
    with mysql_client.connect(database) as connection:
        connection.execute("SELECT 1")
        connection.execute(
            "INSERT INTO user_xiuxian(user_id,stone,exp,sect_contribution) "
            "VALUES('u',10,8,3)"
            if contribution
            else "INSERT INTO user_xiuxian(user_id,stone,exp) VALUES('u',10,8)"
        )
        connection.commit()


def test_reward_and_compatibility_sources_no_longer_write_player_economy_directly() -> None:
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2'
    sources = [
        ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/package_reward/grants.py').read_text(encoding="utf-8"),
        ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/compensation/presentation/common.py').read_text(encoding="utf-8"),
        ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/partner.py').read_text(encoding="utf-8"),
        ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/rift/presentation/riftmake.py').read_text(encoding="utf-8"),
    ]
    for source in sources:
        assert ".update_ls(" not in source
        assert ".update_exp(" not in source
        assert ".update_user_sect_contribution(" not in source


def test_experience_normalization_command_uses_player_economy_application() -> None:
    source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("@del_exp_decimal.handle") : source.index("@daily_info.handle")]
    assert "player_economy_application.normalize_experience(" in handler
    assert "_sql_message().del_exp_decimal(" not in handler
