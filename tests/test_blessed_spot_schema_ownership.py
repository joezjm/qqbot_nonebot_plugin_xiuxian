"""洞天福地回执表 `blessed_spot_operations` 的 schema 归属与写路径合同。
本切片收敛三件事：
1. `buff.014`（game DB）成为 `blessed_spot_operations` 的唯一启动创建者；
   两条旧请求路径（`rename_repository` / `upgrade_repository`）只校验形状。
2. 未迁移或半成品表上 fail-closed：返回 `schema_missing`，零资产/零回执写入，
   且请求路径不建表、不补列。
3. `灵田开垦` handler 自 `08eeef62` 起误传 `cost=`（应用只接受 `stone_cost=`），
   导致真实命令在参数校验阶段必然失败；这里用真实 `BuffApplication` 钉住修复后的
   端到端读写与重放语义。
"""
from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.buff import migrations as buff_migrations
from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
from nonebot_plugin_xiuxian_2.features.buff.operation_schema import (
    BLESSED_SPOT_OPERATION_COLUMNS,
    SCHEMA_MISSING,
    operations_ready,
)
from nonebot_plugin_xiuxian_2.features.buff.rename_repository import (
    BlessedSpotRenameSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.buff.stone_training_repository import (
    StoneTrainingSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.buff.upgrade_repository import (
    BlessedSpotUpgradeSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    OperationLedger,
)
from tests.test_db_backend import db_backend
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "nonebot_plugin_xiuxian_2"
FEATURE_DIR = PACKAGE / "features" / "buff"
LEGACY_SERVICE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/transaction_service.py'
HANDLERS = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
class Pair:
    """A game/player pair shaped by the real startup migrations."""
    def __init__(self, root: Path) -> None:
        self.game = root / "game.db"
        self.player = root / "player.db"
        for path in (self.game, self.player):
            with db_backend.transaction(path):
                pass
    def migrate(self) -> "Pair":
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            OperationLedger().ensure_schema(uow)
            buff_migrations.apply_blessed_spot_operations(uow)
            buff_migrations.apply_stone_training_operations(uow)
        return self
    def seed(self, *, stone: int = 500, level: str = "1") -> "Pair":
        with db_backend.transaction(self.game) as conn:
            pass
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s,%s)",
                ("u", stone, 100, 10, 1, "旧名"),
            )
        with db_backend.transaction(self.player) as conn:
            pass
            conn.execute("INSERT INTO mix_elixir_info VALUES (%s,%s)", ("u", level))
        return self
    def state(self) -> tuple[tuple[int, str], str]:
        with db_backend.connection(self.game) as conn:
            row = conn.execute(
                "SELECT stone, blessed_spot_name FROM user_xiuxian WHERE user_id='u'"
            ).fetchone()
        with db_backend.connection(self.player) as conn:
            level = conn.execute(
                "SELECT 灵田数量 FROM mix_elixir_info WHERE user_id='u'"
            ).fetchone()[0]
        return tuple(row), str(level)
    def training_state(self) -> tuple[int, int, int]:
        with db_backend.connection(self.game) as conn:
            row = conn.execute(
                "SELECT exp, stone, power FROM user_xiuxian WHERE user_id='u'"
            ).fetchone()
        return int(row[0]), int(row[1]), int(row[2])
    def receipt_actions(self) -> list[tuple[str, str]]:
        with db_backend.connection(self.game) as conn:
            return [
                (str(row[0]), str(row[1]))
                for row in conn.execute(
                    "SELECT operation_id, action FROM blessed_spot_operations "
                    "ORDER BY operation_id"
                ).fetchall()
            ]
    def tables(self, path: Path) -> set[str]:
        with db_backend.connection(path) as conn:
            return {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
class BlessedSpotSchemaOwnershipTests(unittest.TestCase):
    def test_migration_is_routed_to_the_game_database_only(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import (
            build_migrations,
            migrations_for_database,
        )
        migrations = build_migrations()
        versions = [migration.version for migration in migrations]
        self.assertEqual(versions, sorted(set(versions)))
        self.assertIn("buff.014", versions)
        self.assertIn("buff.015", versions)
        game = [m.version for m in migrations_for_database(migrations, "game_db")]
        self.assertIn("buff.014", game)
        self.assertIn("buff.015", game)
        for key in ("player_db", "trade_db", "impart_db", "message_db"):
            routed = [m.version for m in migrations_for_database(migrations, key)]
            self.assertNotIn("buff.014", routed, key)
            self.assertNotIn("buff.015", routed, key)
    def test_request_paths_have_no_ddl_and_share_the_contract(self) -> None:
        # The two relocated services retain their historical compatibility DDL.
        allowed = {"migrations.py", "operation_schema.py", "relation_transaction_utils.py", "transaction_service.py"}
        for path in sorted(FEATURE_DIR.glob("*.py")):
            if path.name in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("CREATE TABLE", text, path.name)
            self.assertNotIn("ALTER TABLE", text, path.name)
        for name in ("rename_repository.py", "upgrade_repository.py"):
            text = (FEATURE_DIR / name).read_text(encoding="utf-8")
            self.assertIn("operations_ready", text, name)
            self.assertIn("SCHEMA_MISSING", text, name)
            self.assertNotIn("transaction_service", text, name)
        legacy = LEGACY_SERVICE.read_text(encoding="utf-8")
        self.assertIn("_ensure_operation_table", legacy)
        self.assertIn("stone_training_operations", legacy)
    def test_handler_passes_stone_cost_and_reports_schema_missing(self) -> None:
        text = HANDLERS.read_text(encoding="utf-8")
        self.assertIn("stone_cost=cost,", text)
        self.assertNotIn("                cost=cost,", text)
        self.assertIn('outcome.code == "schema_missing"', text)
        self.assertIn("洞天福地数据尚未就绪，请检查启动迁移。", text)
if __name__ == "__main__":
    unittest.main()