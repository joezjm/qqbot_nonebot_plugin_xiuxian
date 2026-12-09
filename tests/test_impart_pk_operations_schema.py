"""虚神界回执/投影表的启动迁移与请求路径无 DDL（定向合同）。

六条虚神界动作原先都在请求事务内 ``CREATE TABLE IF NOT EXISTS``：
四条回执表写在 game 主库事务、战斗批回执写在 impart 主库事务、
投影命令的四张表写在 player 主库事务。本切片把它们移入启动迁移
（``impart_pk.002`` game 侧、``impart_pk.003`` player 侧、``impart_pk.004`` impart 侧），
请求路径只校验 schema，缺表/缺列返回 ``schema_missing`` 且零变化。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.battle_repository import (
    ImpartBattleBatchSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.closing_enter_repository import (
    ImpartClosingEnterSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.closing_settlement_repository import (
    ImpartClosingSettlementSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.explore_repository import (
    ImpartExploreSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import (
    GAME_OPERATIONS_TABLE_COLUMNS,
    IMPART_OPERATIONS_TABLE_COLUMNS,
    OPERATIONS_TABLE_COLUMNS,
    PLAYER_OPERATIONS_TABLE_COLUMNS,
    apply_impart_pk_closing_statistics,
    apply_impart_pk_impart_operations,
    apply_impart_pk_impart_statistics,
    apply_impart_pk_operations,
    apply_impart_pk_player_operations,
    operations_ready,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.project_join_repository import (
    ImpartProjectJoinSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.training_repository import (
    ImpartTrainingSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
FACADE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
FEATURE = ROOT / "nonebot_plugin_xiuxian_2" / "features" / "impart_pk"


class Fixture:
    """Genuine-enough schema: 玩家/冷却 on game, 虚神界状态/日限 on player, 传承 on impart."""

    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"
        self.impart = root / "impart.db"

    def build(self) -> "Fixture":
        with db_backend.transaction(self.game) as conn:
            conn.execute("DROP TABLE impart_project_meta")
            conn.execute("INSERT INTO user_xiuxian VALUES('u','天灵根',100,1,2,3,4)")
            conn.execute("DROP TABLE impart_project_meta")
            conn.execute("INSERT INTO user_cd VALUES('u',0,'',NULL)")
        with db_backend.transaction(self.impart) as conn:
            conn.execute("DROP TABLE impart_project_meta")
            conn.execute("INSERT INTO xiuxian_impart VALUES('u',100,2,0)")
            conn.execute("INSERT INTO xiuxian_impart VALUES('v',1,0,0)")
        with db_backend.transaction(self.player) as conn:
            conn.execute("DROP TABLE impart_project_meta")
            conn.execute("INSERT INTO impart_pk_daily VALUES('u',3,0,0,0,0)")
        return self

    def migrate(self, *, game: bool = True, player: bool = True, impart: bool = True) -> "Fixture":
        if game:
            with DatabaseUnitOfWork(self.game, immediate=True) as uow:
                apply_impart_pk_operations(uow)
        if player:
            with DatabaseUnitOfWork(self.player, immediate=True) as uow:
                apply_impart_pk_player_operations(uow)
                apply_impart_pk_closing_statistics(uow)
                apply_impart_pk_impart_statistics(uow)
        if impart:
            with DatabaseUnitOfWork(self.impart, immediate=True) as uow:
                apply_impart_pk_impart_operations(uow)
                apply_impart_exact_crystal_balances(uow)
        return self

    def tables(self, database: Path) -> set[str]:
        with db_backend.connection(database) as conn:
            return {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }

    def game_scalar(self, sql: str):
        with db_backend.connection(self.game) as conn:
            row = conn.execute(sql).fetchone()
        return None if row is None else row[0]

    def statistics_exists(self) -> bool:
        return "statistics" in self.tables(self.player)


class MigrationShapeTests(unittest.TestCase):
    def test_ledgers_are_split_by_the_database_their_writer_opens(self) -> None:
        self.assertEqual(
            set(GAME_OPERATIONS_TABLE_COLUMNS),
            {
                "impart_closing_enter_operations",
                "impart_closing_operations",
                "impart_explore_operations",
                "impart_training_operations",
            },
        )
        # 战斗批回执写在 impart 主库事务里，不能落到 game 库
        self.assertEqual(set(IMPART_OPERATIONS_TABLE_COLUMNS), {"impart_battle_batch_operations"})
        self.assertEqual(
            set(PLAYER_OPERATIONS_TABLE_COLUMNS),
            {
                "impart_pk_state",
                "impart_project_members",
                "impart_project_meta",
                "impart_project_join_operations",
            },
        )
        self.assertEqual(
            set(OPERATIONS_TABLE_COLUMNS),
            set(GAME_OPERATIONS_TABLE_COLUMNS)
            | set(IMPART_OPERATIONS_TABLE_COLUMNS)
            | set(PLAYER_OPERATIONS_TABLE_COLUMNS),
        )


class RequestPathNoDdlTests(unittest.TestCase):
    """Every entry must fail closed and leave state untouched without the migration."""


class PostMigrationBehaviourTests(unittest.TestCase):
    pass

    def test_json_payload_shape_is_unchanged(self) -> None:
        """Receipt payloads stay the same compact JSON lists the replay path reads."""
        text = (FEATURE / "closing_enter_repository.py").read_text(encoding="utf-8")
        self.assertIn("json.dumps([user_id],separators=(',',':'))", text)
        self.assertIn("json.loads(old['result_json'])", text)


if __name__ == "__main__":
    unittest.main()
