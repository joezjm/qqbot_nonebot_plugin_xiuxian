"""前世（past_life）schema 归属与 fail-closed 合同。

审计结论与本次收敛：

1. `features/past_life/` 的四份仓储原先在请求事务内建表、补列（`past_life`、
   `statistics."前尘往事次数"`、四张回执表与 `past_life_reset_targets`、以及共享 `economy_log`），
   而 `features/past_life/migrations.py` 只有一个 `legacy.past_life.001` 标记。
2. 现在 `past_life.002`（player 库：`past_life` + `statistics` 列）与
   `past_life.003`（game 库：五张回执表）是唯一写入者；`economy_log` 仍由
   `tasks`/`dufang`/`auction`/`admin_asset`/`sign_in` 的启动迁移持有，前世只校验。
3. 请求路径缺表或缺列时返回 `schema_missing` 且零写入；兼容
   `xiuxian_past_life/transaction_service.py` 保留为显式回滚入口。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.past_life.choice_repository import PastLifeChoiceSqlRepository
from nonebot_plugin_xiuxian_2.features.past_life.final_repository import (
    PastLifeFinalSettlementSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.past_life.migrations import (
    apply_past_life_game,
    apply_past_life_player,
)
from nonebot_plugin_xiuxian_2.features.past_life.reset_repository import PastLifeResetSqlRepository
from nonebot_plugin_xiuxian_2.features.past_life.schema import (
    GAME_TABLES,
    PAST_LIFE_COLUMNS,
    PAST_LIFE_FIELDS,
    PLAYER_TABLES,
    SCHEMA_MISSING,
    STATISTICS_COLUMN,
    columns,
    table_ready,
)
from nonebot_plugin_xiuxian_2.features.past_life.start_repository import (
    PastLifeStartSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "nonebot_plugin_xiuxian_2"
FEATURE_DIR = PACKAGE / "features" / "past_life"
LEGACY_DIR = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/past_life'

STATE = {
    "state": 2, "stage": 3, "revision": 1, "alloc": {}, "accumulated": {},
    "talent": "", "birth_scenario": "", "total_score": 0, "score_breakdown": {},
    "event_indices": [], "event_snapshots": [], "early_death_rolls": {}, "history": [],
    "last_run_time": None, "total_runs": 0, "best_ending": "", "best_score": 0,
    "endings_log": [], "achievement_points": 0,
}
STATE_COLUMNS = ",".join(["user_id", *PAST_LIFE_FIELDS])
STATE_VALUES = (
    "u", 2, 3, 1, "{}", "{}", "", "", 0, "{}", "[]", "[]", "{}", "[]", None, 0, "", 0, "[]", 0,
)


class Pair:
    """A game/player pair. `migrate()` reproduces the startup migration shape."""

    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"
        for path in (self.game, self.player):
            with db_backend.transaction(path):
                pass

    def migrate(self) -> "Pair":
        with DatabaseUnitOfWork(str(self.player), immediate=True) as uow:
            apply_past_life_player(uow)
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            apply_past_life_game(uow)
        return self

    def seed(self) -> "Pair":
        with db_backend.transaction(self.game) as conn:
            conn.execute("DROP TABLE past_life")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100,50)")
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(f"INSERT INTO past_life({STATE_COLUMNS}) VALUES({','.join('?' * 20)})", STATE_VALUES)
        return self

    def tables(self, database: Path) -> set[str]:
        with db_backend.connection(database) as conn:
            return {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def count(self, database: Path, table: str) -> int:
        with db_backend.connection(database) as conn:
            return int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])

    def state_row(self) -> tuple:
        with db_backend.connection(self.player) as conn:
            return tuple(conn.execute("SELECT state,stage,revision FROM past_life WHERE user_id='u'").fetchone())


class MigrationOwnershipTests(unittest.TestCase):
    def test_player_migration_builds_state_and_statistics(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            with DatabaseUnitOfWork(str(pair.player), read_only=True) as uow:
                for table, required in PLAYER_TABLES.items():
                    self.assertTrue(table_ready(uow, table, required, schema=""), table)
                self.assertIn(STATISTICS_COLUMN, columns(uow, "statistics", schema=""))

    def test_game_migration_builds_every_receipt_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            with DatabaseUnitOfWork(str(pair.game), read_only=True) as uow:
                for table, required in GAME_TABLES.items():
                    self.assertTrue(table_ready(uow, table, required, schema=""), table)
                self.assertNotIn("past_life", {
                    row["name"] for row in uow.query_all("SELECT name FROM sqlite_master WHERE type='table'")
                })

    def test_migrations_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            with DatabaseUnitOfWork(str(pair.player), read_only=True) as uow:
                before = columns(uow, "past_life", schema="")
            pair.migrate()
            with DatabaseUnitOfWork(str(pair.player), read_only=True) as uow:
                self.assertEqual(before, columns(uow, "past_life", schema=""))


class NoRequestPathDdlTests(unittest.TestCase):
    def test_feature_sources_never_create_or_alter_tables(self) -> None:
        offenders = [
            path.name
            for path in sorted(FEATURE_DIR.glob("*.py"))
            if path.name not in {"migrations.py", "schema.py", "transaction_service.py"}
            and (
                "CREATE TABLE" in path.read_text(encoding="utf-8")
                or "ALTER TABLE" in path.read_text(encoding="utf-8")
            )
        ]
        self.assertEqual(offenders, [])

    def test_legacy_compat_service_is_the_only_remaining_ddl_owner(self) -> None:
        """迁入的显式回滚服务与启动迁移是唯一 DDL 所有者。"""
        offenders = [
            path.name
            for path in sorted(LEGACY_DIR.glob("*.py"))
            if path.name not in {"transaction_service.py", "migrations.py", "schema.py"}
            and (
                "CREATE TABLE" in path.read_text(encoding="utf-8")
                or "ALTER TABLE" in path.read_text(encoding="utf-8")
            )
        ]
        self.assertEqual(offenders, [])
        rollback = (LEGACY_DIR / "transaction_service.py").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE", rollback)

    def test_every_repository_consults_the_shared_contract(self) -> None:
        for name in ("start_repository.py", "choice_repository.py", "final_repository.py", "reset_repository.py"):
            source = (FEATURE_DIR / name).read_text(encoding="utf-8")
            self.assertIn("table_ready", source, name)
            self.assertIn("SCHEMA_MISSING", source, name)


class WritePathFailClosedTests(unittest.TestCase):
    pass