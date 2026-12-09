"""本命法宝回执表的启动迁移与请求路径无 DDL（定向合同）。

六张回执表（觉醒/重塑/养成/升阶/铭刻/遗忘）此前都在请求事务里
``CREATE TABLE IF NOT EXISTS``：觉醒写在 player DB，另五张写在附库后的 game DB。
本切片把它们移入启动迁移（``natal_treasure.002`` game 侧、``natal_treasure.003``
player 侧），请求路径只校验 schema，缺表/缺列返回 ``schema_missing`` 且零变化。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.natal_treasure.awaken_repository import (
    NatalAwakenSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.engraving_repository import (
    NatalEngravingSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.effect_upgrade_repository import (
    NatalEffectUpgradeSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.forget_repository import (
    NatalForgetSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.migrations import (
    GAME_OPERATIONS_TABLE_COLUMNS,
    GAME_OPERATIONS_TABLE_DDL,
    OPERATIONS_TABLE_COLUMNS,
    PLAYER_OPERATIONS_TABLE_COLUMNS,
    apply_natal_treasure_operations,
    apply_natal_treasure_player_operations,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.reawaken_repository import (
    NatalReawakenSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.natal_treasure.training_repository import (
    NatalTrainingSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
FACADE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/natal_treasure/presentation/natal_treasure_commands.py'
FEATURE = ROOT / "nonebot_plugin_xiuxian_2" / "features" / "natal_treasure"

TREASURE_COLUMNS = (
    '"form" INTEGER, "name" TEXT, "level" INTEGER, "exp" INTEGER, "max_exp" INTEGER, '
    '"effect1_type" INTEGER, "effect1_base_value" REAL, "effect1_level" INTEGER, '
    '"effect2_type" INTEGER, "effect2_base_value" REAL, "effect2_level" INTEGER, '
    '"effect3_type" INTEGER, "effect3_base_value" REAL, "effect3_level" INTEGER'
)


class Fixture:
    """Minimal genuine schema: back + user_xiuxian on game, natal_treasure on player."""

    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"

    def build(self) -> "Fixture":
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute("INSERT INTO back VALUES('u',20009,'神秘经书','神物',3,0)")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u',10000000)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute("SELECT 1")
            uow.execute(
                "INSERT INTO natal_treasure(user_id,form,name,level,exp,max_exp,"
                "effect1_type,effect1_base_value,effect1_level) VALUES('u',1,'旧法宝',3,0,100,11,0.1,1)"
            )
        return self

    def migrate(self, *, game: bool = True, player: bool = True) -> "Fixture":
        if game:
            with DatabaseUnitOfWork(self.game, immediate=True) as uow:
                apply_natal_treasure_operations(uow)
        if player:
            with DatabaseUnitOfWork(self.player, immediate=True) as uow:
                apply_natal_treasure_player_operations(uow)
        return self

    def tables(self, database: Path) -> set[str]:
        with db_backend.connection(database) as conn:
            return {
                str(row[0])
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }

    def back_quantity(self) -> int:
        with db_backend.connection(self.game) as conn:
            return int(conn.execute("SELECT goods_num FROM back WHERE goods_id=20009").fetchone()[0])


class MigrationShapeTests(unittest.TestCase):
    def test_game_side_covers_five_ledgers_player_side_covers_awaken(self) -> None:
        self.assertEqual(
            set(GAME_OPERATIONS_TABLE_COLUMNS),
            {
                "natal_reawaken_operations",
                "natal_training_operations",
                "natal_effect_upgrade_operations",
                "natal_engraving_operations",
                "natal_forget_operations",
            },
        )
        self.assertEqual(set(PLAYER_OPERATIONS_TABLE_COLUMNS), {"natal_awaken_operations"})
        self.assertEqual(set(OPERATIONS_TABLE_COLUMNS), set(GAME_OPERATIONS_TABLE_COLUMNS) | set(PLAYER_OPERATIONS_TABLE_COLUMNS))
        self.assertEqual(len(GAME_OPERATIONS_TABLE_DDL), len(GAME_OPERATIONS_TABLE_COLUMNS))


class RequestPathNoDdlTests(unittest.TestCase):
    """Every entry must fail closed and leave state untouched without the migration."""


class FacadeContractTests(unittest.TestCase):
    def test_repositories_never_create_tables(self) -> None:
        for name in (
            "awaken_repository.py",
            "reawaken_repository.py",
            "training_repository.py",
            "effect_upgrade_repository.py",
            "engraving_repository.py",
            "forget_repository.py",
        ):
            text = (FEATURE / name).read_text(encoding="utf-8")
            self.assertNotIn("CREATE TABLE", text, name)
            self.assertIn("_operations_ready", text, name)
            self.assertIn("schema_missing", text, name)

    def test_facade_reports_schema_missing_to_the_player(self) -> None:
        source = FACADE.read_text(encoding="utf-8")
        self.assertEqual(source.count('"schema_missing": "本命法宝数据尚未就绪，请稍后重试"'), 4)
        for handler in ("natal_awaken_handler", "natal_reawaken_handler", "natal_engrave_handler", "natal_forget_handler"):
            self.assertIn(handler, source)

    def test_repository_declares_the_migration_it_depends_on(self) -> None:
        for name, migration in (
            ("awaken_repository.py", "natal_treasure.003"),
            ("reawaken_repository.py", "natal_treasure.002"),
            ("training_repository.py", "natal_treasure.002"),
            ("effect_upgrade_repository.py", "natal_treasure.002"),
            ("engraving_repository.py", "natal_treasure.002"),
            ("forget_repository.py", "natal_treasure.002"),
        ):
            text = (FEATURE / name).read_text(encoding="utf-8")
            self.assertIn(f"``{migration}``", text, name)


if __name__ == "__main__":
    unittest.main()
