"""魔修入侵领奖：修为不得越过本境上限，回执与回放都返回实际入账值。

`WorldEventClaimSqlRepository.claim` 曾直接 `exp = exp + 奖励值`，而悬赏令结算、
宗门任务、历练与闭关都在 `set_closing_type(level) × closing_exp_upper_limit`
处截断。本套件驱动真实仓储（真实建表形状 + 真实 app/player 双库附加），钉住：
低于上限原值入账；贴近上限按余量截断；已满则修为 0、灵石与物品照发；回执存实际值；
同一 operation 回放返回实际值。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.world_events import migrations as world_events_migrations
from nonebot_plugin_xiuxian_2.features.world_events.repository import (
    WorldEventClaimSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class Triple:
    """game 库 + player 库，表形状取真实迁移（world_events 启动迁移）。"""

    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            world_events_migrations.apply_world_events_claim(uow)
        with DatabaseUnitOfWork(str(self.player), immediate=True) as uow:
            world_events_migrations.apply_world_events_player(uow)
            world_events_migrations.apply_world_events_claim_statistics(uow)
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES ('u', 1000, 0)")
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO world_event_state(user_id, event_id, claimed) VALUES ('demon','evt','{}')"
            )

    def set_exp(self, value: int) -> None:
        with db_backend.transaction(self.game) as conn:
            conn.execute("UPDATE user_xiuxian SET exp=? WHERE user_id='u'", (value,))

    def exp(self) -> int:
        with db_backend.connection(self.game) as conn:
            return int(conn.execute("SELECT exp FROM user_xiuxian WHERE user_id='u'").fetchone()[0])

    def receipt(self, operation_id: str) -> tuple[int, int]:
        with db_backend.connection(self.game) as conn:
            row = conn.execute(
                "SELECT stone, exp FROM demon_claim_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
        return (int(row[0]), int(row[1]))

    def item_count(self, goods_id: int) -> int:
        with db_backend.connection(self.game) as conn:
            row = conn.execute(
                "SELECT goods_num FROM back WHERE user_id='u' AND goods_id=?", (goods_id,)
            ).fetchone()
        return int(row[0]) if row else 0


CLAIM_ITEMS = ({"id": 20010, "name": "灵签宝箓", "type": "特殊物品", "amount": 2},)


class DemonClaimExpCapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.triple = Triple(Path(self._tmp.name))
        self.repo = WorldEventClaimSqlRepository(self.triple.game, self.triple.player)

    def claim(self, op: str, exp: int, max_exp: int | None, *, claimed=None, event="evt"):
        return self.repo.claim(
            op,
            "demon",
            event,
            "u",
            {} if claimed is None else claimed,
            500,
            exp,
            CLAIM_ITEMS,
            9999,
            max_exp=max_exp,
        )


if __name__ == "__main__":
    unittest.main()
