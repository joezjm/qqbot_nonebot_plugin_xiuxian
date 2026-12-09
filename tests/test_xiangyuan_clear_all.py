from __future__ import annotations

from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.features.base.migrations import (
    apply_base_xiangyuan,
    apply_base_xiangyuan_player,
)
from nonebot_plugin_xiuxian_2.features.base.xiangyuan_repository import XiangyuanSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


@pytest.fixture
def xiangyuan(tmp_path):
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with DatabaseUnitOfWork(game, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES ('giver', 1000)")
        uow.execute("INSERT INTO user_xiuxian VALUES ('receiver', 0)")
        uow.execute(
            "SELECT 1"


        )
        uow.execute("INSERT INTO back VALUES ('giver',101,'符剑','装备',5,'','',0,0)")
        apply_base_xiangyuan(uow)
    with DatabaseUnitOfWork(player, immediate=True) as uow:
        apply_base_xiangyuan_player(uow)
    return game, player, XiangyuanSqlRepository(game, player)


def _create(repository, *, operation_id="gift", quantity=2, stone=100):
    return repository.create(
        operation_id, "group", "giver", "赠礼者", stone,
        [{"goods_id": 101, "name": "符剑", "type": "装备", "quantity": quantity}],
        2, 10,
    )


def _state(game):
    with mysql_client.connect(game) as conn:
        return (
            int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id='giver'").fetchone()[0]),
            int(conn.execute("SELECT goods_num FROM back WHERE user_id='giver' AND goods_id=101").fetchone()[0]),
            int(conn.execute("SELECT COUNT(*) FROM xiangyuan_gifts").fetchone()[0]),
            int(conn.execute("SELECT next_gift_id FROM xiangyuan_groups WHERE group_id='group'").fetchone()[0]),
        )


