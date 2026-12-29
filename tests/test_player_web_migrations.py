"""`player_web.001`：迁移注册、建表脚本一致性，以及在隔离库上的幂等执行。

MySQL 上工作单元不执行 DDL，表与索引来自建表脚本（新装 10/90 号文件，已有部署 91 号文件）；
迁移里的建表语句只核对存在性。所以这里同时校验三份脚本与迁移声明的列、索引一致。
"""

from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.player_web import repository
from nonebot_plugin_xiuxian_2.features.player_web.migrations import MIGRATION_VERSION, apply_player_web

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "nonebot_plugin_xiuxian_2" / "infrastructure" / "database" / "schema"
COLUMNS = ["token_hash", "kind", "user_id", "landing", "expires_at", "created_at"]
INDEXES = {
    repository.USER_INDEX: ["user_id", "created_at"],
    repository.EXPIRES_INDEX: ["expires_at"],
}
ISOLATED = bool(os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX") and os.environ.get("XIUXIAN_MYSQL_USER"))


def _create_table_block(text: str) -> str:
    match = re.search(r"CREATE TABLE IF NOT EXISTS `player_web_tickets` \((.*?)\n\) ENGINE", text, re.S)
    assert match, "player_web_tickets 建表语句缺失"
    return match.group(1)


def _columns(block: str) -> list[str]:
    names = re.findall(r"^\s*`(\w+)`\s+[A-Z]", block, re.M)
    return [name for name in names if name != "rowid"]


class RegistrationTests(unittest.TestCase):
    def test_migration_is_registered_for_the_game_database_only(self) -> None:
        import nonebot

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, build_registry, migrations_for_database

        migrations = build_migrations()
        selected = [m for m in migrations if m.version == MIGRATION_VERSION]
        self.assertEqual(1, len(selected))
        self.assertIs(apply_player_web, selected[0].apply)
        self.assertIn(selected[0], migrations_for_database(migrations, "game_db"))
        for key in ("player_db", "trade_db", "impart_db", "message_db"):
            self.assertNotIn(selected[0], migrations_for_database(migrations, key))
        features = {feature.key: feature for feature in build_registry().features}
        self.assertEqual(MIGRATION_VERSION, features["player_web"].migration_version)


class SchemaFileTests(unittest.TestCase):
    def test_migration_declares_the_documented_columns_and_indexes(self) -> None:
        table = repository.SCHEMA_STATEMENTS[0]
        declared = re.findall(r"^\s*(\w+)\s+(?:TEXT|INTEGER)", table, re.M)
        self.assertEqual(COLUMNS, declared)
        for name, columns in INDEXES.items():
            statement = next(s for s in repository.SCHEMA_STATEMENTS if name in s)
            self.assertIn(f"ON player_web_tickets({', '.join(columns)})", statement)

    def test_fresh_install_and_upgrade_scripts_agree(self) -> None:
        fresh = _create_table_block((SCHEMA / "10-game_data.sql").read_text(encoding="utf-8"))
        upgrade = _create_table_block((SCHEMA / "91-core-runtime.sql").read_text(encoding="utf-8"))
        self.assertEqual(fresh, upgrade)
        self.assertEqual(COLUMNS, _columns(fresh))
        self.assertIn("PRIMARY KEY (`token_hash`)", fresh)
        self.assertRegex(fresh, r"`user_id` VARCHAR\(191\) NOT NULL")
        indexes = (SCHEMA / "90-indexes.sql").read_text(encoding="utf-8")
        runtime = (SCHEMA / "91-core-runtime.sql").read_text(encoding="utf-8")
        for name, columns in INDEXES.items():
            with self.subTest(index=name):
                quoted = ", ".join(f"`{column}`" for column in columns)
                self.assertIn(f"CREATE INDEX `{name}` ON `player_web_tickets` ({quoted});", indexes)
                self.assertIn(f"index_name = '{name}'", runtime)
                self.assertIn(f"CREATE INDEX `{name}` ON `player_web_tickets` ({quoted.replace(', ', ',')})", runtime)

    def test_fresh_install_places_the_table_in_game_data(self) -> None:
        text = (SCHEMA / "10-game_data.sql").read_text(encoding="utf-8")
        before = text[: text.index("CREATE TABLE IF NOT EXISTS `player_web_tickets`")]
        self.assertEqual("game_data", re.findall(r"^USE `(\w+)`", before, re.M)[-1])
        runtime = (SCHEMA / "91-core-runtime.sql").read_text(encoding="utf-8")
        before = runtime[: runtime.index("CREATE TABLE IF NOT EXISTS `player_web_tickets`")]
        self.assertEqual("game_data", re.findall(r"^USE `(\w+)`", before, re.M)[-1])


@unittest.skipUnless(ISOLATED, "needs the isolated test schemas (XIUXIAN_MYSQL_SCHEMA_PREFIX)")
class IsolatedDatabaseTests(unittest.TestCase):
    def test_migration_is_idempotent_and_the_table_matches(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import schema_for

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "xiuxian.db"
            for _ in range(2):
                with DatabaseUnitOfWork(database) as uow:
                    apply_player_web(uow)
            schema, _ = schema_for(database)
            self.assertTrue(schema.startswith(os.environ["XIUXIAN_MYSQL_SCHEMA_PREFIX"]))
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                columns = [
                    row["COLUMN_NAME"]
                    for row in uow.query_all(
                        "SELECT COLUMN_NAME FROM information_schema.columns WHERE table_schema = ? "
                        "AND table_name = 'player_web_tickets' AND COLUMN_NAME <> 'rowid' ORDER BY ORDINAL_POSITION",
                        (schema,),
                    )
                ]
                indexes: dict[str, list[str]] = {}
                for row in uow.query_all(
                    "SELECT INDEX_NAME, COLUMN_NAME FROM information_schema.statistics WHERE table_schema = ? "
                    "AND table_name = 'player_web_tickets' ORDER BY INDEX_NAME, SEQ_IN_INDEX",
                    (schema,),
                ):
                    indexes.setdefault(row["INDEX_NAME"], []).append(row["COLUMN_NAME"])
        self.assertEqual(COLUMNS, columns)
        self.assertEqual(["token_hash"], indexes["PRIMARY"])
        for name, expected in INDEXES.items():
            self.assertEqual(expected, indexes.get(name))


if __name__ == "__main__":
    unittest.main()
