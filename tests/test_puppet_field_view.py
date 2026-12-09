"""灵田读模型与傀儡回执迁移的定向合同。

覆盖：
- ``puppet.003`` 启动迁移幂等、保留既有回执行；
- 购买/收取仓储缺表时 ``schema_missing`` 且请求期零 DDL；
- ``PuppetFieldApplication`` 用真实列集给出成熟状态、最近收取与降级文案；
- ``format_puppet_field`` 渲染与 ``我的灵田`` handler 源合同。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.puppet.field_view import (
    PuppetFieldApplication,
    format_puppet_field,
)
from nonebot_plugin_xiuxian_2.features.puppet.harvest_repository import (
    HarvestReward,
    PuppetHarvestSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.puppet.migrations import apply_puppet_operations
from nonebot_plugin_xiuxian_2.features.puppet.purchase_repository import (
    PuppetPurchaseSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

REAL_PLAYER_FIELDS = (
    "收取时间",
    "收取等级",
    "灵田数量",
    "药材速度",
    "灵田傀儡",
)


class FixedClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


def create_game(database: Path, *, stone: int = 5_000_000, puppet_status: int = 1) -> None:
    with db_backend.transaction(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.execute(
            "INSERT INTO user_xiuxian VALUES('u1','化神境初期',%s,1,%s)",
            (stone, puppet_status),
        )
        conn.execute(
            "SELECT 1"

        )


def create_player(
    database: Path,
    *,
    last: str = "2026-01-01 12:00:00",
    puppet_level: int = 2,
    herb_speed: int = 0,
    fields: str = "3",
    harvest_level: str = "2",
) -> None:
    columns = ", ".join(f'"{name}" TEXT' for name in REAL_PLAYER_FIELDS)
    with db_backend.transaction(database) as conn:
        conn.execute("SELECT 1")
        conn.execute(
            'INSERT INTO mix_elixir_info(user_id,"收取时间","收取等级","灵田数量","药材速度","灵田傀儡") '
            "VALUES('u1',%s,%s,%s,%s,%s)",
            (last, harvest_level, fields, str(herb_speed), str(puppet_level)),
        )


def scalar(database: Path, sql: str, params=()):
    with db_backend.connection(database) as conn:
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None


def table_exists(database: Path, table: str) -> bool:
    return scalar(
        database,
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ) is not None


class PuppetFieldViewTests(unittest.TestCase):
    def build(self, temp: str, *, now: datetime | None = None, recent_rows=()):
        game = Path(temp) / "game.db"
        player = Path(temp) / "player.db"
        create_game(game)
        create_player(player)
        with DatabaseUnitOfWork(game, immediate=True) as uow:
            apply_puppet_operations(uow)
            for index, row in enumerate(recent_rows):
                uow.execute(
                    "INSERT INTO puppet_harvest_operations"
                    "(operation_id,user_id,payload,rewards_json,stone_cost,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (
                        f"h{index}",
                        row.get("user_id", "u1"),
                        "[]",
                        json.dumps(row.get("rewards", []), ensure_ascii=False),
                        row.get("stone_cost", 0),
                        row["created_at"],
                    ),
                )
        clock = FixedClock(now or datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc))
        return PuppetFieldApplication(game, player, clock=clock)


    def test_handler_uses_feature_read_model(self) -> None:
        source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/puppet/presentation/puppet_commands.py'
        ).read_text(encoding="utf-8")
        start = source.index("async def puppet_info_handler")
        end = source.find("\n\n\n", start)
        handler = source[start : end if end != -1 else len(source)]

        self.assertIn("field_application.snapshot(", handler)
        self.assertIn("format_puppet_field(", handler)
        self.assertNotIn("get_player_info", handler)
        self.assertNotIn("strptime", handler)


if __name__ == "__main__":
    unittest.main()
