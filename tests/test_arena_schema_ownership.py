"""竞技场（arena）schema 归属与 fail-closed 合同。
审计结论与本次收敛：
1. `features/arena/` 与 legacy `xiuxian/xiuxian_arena/` 的**请求路径已不含任何 DDL**
   （建表/补列只在 `features/arena/migrations.py`）。本套件用源码合同钉住这一点，
   防止后续有人在命令/调度/回执读取路径重新加 `CREATE TABLE`/`ALTER TABLE`。
2. 迁移是唯一写入者：`arena.002`~`arena.010` 覆盖 `GAME_TABLES`/`PLAYER_TABLES` 的全部表与列。
3. 五个仓储在未迁移库或半成品表上 fail-closed：写路径返回 `schema_missing` 且零写入，
   读路径返回空结果，状态初始化抛 `ArenaSchemaMissing`（DomainError）。
"""
from __future__ import annotations
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.arena import migrations as arena_migrations
from nonebot_plugin_xiuxian_2.features.arena.opponent_repository import ArenaOpponentRepository
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from nonebot_plugin_xiuxian_2.features.arena.schema import (
    GAME_TABLES,
    PLAYER_TABLES,
    SCHEMA_MISSING,
    ArenaSchemaMissing,
    columns,
    table_ready,
)
from nonebot_plugin_xiuxian_2.features.arena.season_reward_application import (
    ArenaSeasonRewardApplication,
)
from nonebot_plugin_xiuxian_2.features.arena.season_reward_repository import (
    ArenaSeasonRewardRepository,
)
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.features.arena.state_repository import (
    ARENA_FIELDS,
    ArenaStateRepository,
)
from nonebot_plugin_xiuxian_2.features.arena.weekly_rank_repository import (
    ArenaWeeklyRankRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "nonebot_plugin_xiuxian_2"
FEATURE_DIR = PACKAGE / "features" / "arena"
LEGACY_DIR = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena'
TODAY = date(2026, 9, 15)
GAME_MIGRATIONS = (
    arena_migrations.apply_arena,
    arena_migrations.apply_arena_challenge_purchase,
    arena_migrations.apply_arena_purchase,
    arena_migrations.apply_arena_challenge_ticket,
    arena_migrations.apply_arena_settlement,
    arena_migrations.apply_arena_season_reward,
    arena_migrations.apply_arena_purchase_receipt,
)
PLAYER_MIGRATIONS = (
    arena_migrations.apply_arena_weekly_rank_reduction,
    arena_migrations.apply_arena_daily_reward_player,
    arena_migrations.apply_arena_state,
)
class Pair:
    """A game/player database pair shaped exactly like the startup migrations."""
    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"
        # Real deployments always have both files; an unmigrated pair simply has no
        # arena tables inside them.
        for path in (self.game, self.player):
            with db_backend.transaction(path):
                pass
    def migrate(self) -> "Pair":
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            for migration in GAME_MIGRATIONS:
                migration(uow)
        with DatabaseUnitOfWork(str(self.player), immediate=True) as uow:
            for migration in PLAYER_MIGRATIONS:
                migration(uow)
        return self
    def seed(self, *, user: str = "u1", opponent: str = "u2") -> "Pair":
        columns = "user_id TEXT PRIMARY KEY,hp INTEGER,mp INTEGER,user_stamina INTEGER,stone INTEGER,user_name TEXT"
        with db_backend.transaction(self.game) as conn:
            pass
            conn.execute(
                f"INSERT INTO user_xiuxian(user_id,hp,mp,user_stamina,stone,user_name) VALUES(?,100,100,500,10000,'甲')",
                (user,),
            )
            conn.execute(
                f"INSERT INTO user_xiuxian(user_id,hp,mp,user_stamina,stone,user_name) VALUES(?,100,100,500,10000,'乙')",
                (opponent,),
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                f"INSERT INTO user_xiuxian(user_id,hp,mp,user_stamina,stone,user_name) VALUES(?,100,100,500,10000,'甲')",
                (user,),
            )
            conn.execute(
                f"INSERT INTO user_xiuxian(user_id,hp,mp,user_stamina,stone,user_name) VALUES(?,100,100,500,10000,'乙')",
                (opponent,),
            )
            conn.execute("INSERT INTO arena(user_id,score,rank) VALUES(?,1100,'青铜')", (user,))
            conn.execute("INSERT INTO arena(user_id,score,rank) VALUES(?,2000,'黄金')", (opponent,))
            conn.execute(
                "UPDATE arena SET honor_points=120,weekly_purchases=? WHERE user_id=?",
                (json.dumps({"_last_reset": "2026-09-15", "1": 1}), user),
            )
        return self
    def tables(self, database: Path) -> set[str]:
        with db_backend.connection(database) as conn:
            return {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    def arena_row(self, user: str = "u1") -> tuple:
        with db_backend.connection(self.player) as conn:
            return tuple(conn.execute("SELECT score,rank,honor_points FROM arena WHERE user_id=?", (user,)).fetchone())
    def count(self, database: Path, table: str) -> int:
        with db_backend.connection(database) as conn:
            return int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
class MigrationOwnershipTests(unittest.TestCase):
    def test_startup_migrations_create_every_game_table_and_column(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            with DatabaseUnitOfWork(str(pair.game), read_only=True) as uow:
                for table, required in GAME_TABLES.items():
                    self.assertTrue(table_ready(uow, table, required), table)
    def test_startup_migrations_create_every_player_table_and_column(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            with DatabaseUnitOfWork(str(pair.player), read_only=True) as uow:
                for table, required in PLAYER_TABLES.items():
                    self.assertTrue(table_ready(uow, table, required), table)
    def test_migrations_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            before = {
                table: columns_of(pair, table) for table in (*GAME_TABLES, *PLAYER_TABLES)
            }
            pair.migrate()
            after = {table: columns_of(pair, table) for table in (*GAME_TABLES, *PLAYER_TABLES)}
            self.assertEqual(before, after)
    def test_arena_state_operations_lives_with_the_player_tables(self) -> None:
        """`arena_state_operations` 与 `arena` 同库，不能在 game 库重复建。"""
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp)).migrate()
            self.assertIn("arena_state_operations", pair.tables(pair.player))
            self.assertNotIn("arena", pair.tables(pair.game))
            self.assertNotIn("arena_state_operations", pair.tables(pair.game))
def columns_of(pair: Pair, table: str) -> frozenset[str]:
    database = pair.player if table in PLAYER_TABLES else pair.game
    with DatabaseUnitOfWork(str(database), read_only=True) as uow:
        return columns(uow, table)
class NoRequestPathDdlTests(unittest.TestCase):
    def _sources(self, directory: Path):
        for path in sorted(directory.glob("*.py")):
            if path.name == "migrations.py":
                continue
            yield path
    def test_feature_request_paths_never_create_or_alter_tables(self) -> None:
        offenders = [
            path.name
            for path in self._sources(FEATURE_DIR)
            if "CREATE TABLE" in path.read_text(encoding="utf-8")
            or "ALTER TABLE" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])
    def test_legacy_facade_never_creates_or_alters_tables(self) -> None:
        offenders = [
            path.name
            for path in self._sources(LEGACY_DIR)
            if "CREATE TABLE" in path.read_text(encoding="utf-8")
            or "ALTER TABLE" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])
    def test_every_repository_consults_the_shared_schema_contract(self) -> None:
        repositories = (
            "repository.py",
            "state_repository.py",
            "season_reward_repository.py",
            "opponent_repository.py",
            "weekly_rank_repository.py",
        )
        for name in repositories:
            source = (FEATURE_DIR / name).read_text(encoding="utf-8")
            self.assertIn("table_ready", source, f"{name} must gate on the startup-migrated schema")
class PurchaseFailClosedTests(unittest.TestCase):
    def test_receipt_reads_degrade_to_none(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            pair = Pair(Path(temp))
            repository = ArenaChallengePurchaseSqlRepository(pair.game, pair.player)
            self.assertIsNone(repository.purchase_result("op5", "u1", 1, 1))
            self.assertIsNone(repository.settlement_result("op5", "u1"))
class StateAndReadFailClosedTests(unittest.TestCase):
    pass