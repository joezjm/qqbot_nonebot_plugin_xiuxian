"""The schema files the installers ship must be the verified ones.

``docs-bk/database-info/mysql-db`` is where the schema is generated and verified;
``nonebot_plugin_xiuxian_2/infrastructure/database/schema`` is the copy that travels
with the plugin (release archive, Docker plugin package, deployment).  The two
must stay identical, or an installation would create tables that do not match
what the code was verified against.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs-bk" / "database-info" / "mysql-db"
SHIPPED = ROOT / "nonebot_plugin_xiuxian_2" / "infrastructure" / "database" / "schema"
FILES = (
    "00-create-schemas.sql",
    "10-game_data.sql",
    "20-player_data.sql",
    "30-trade_data.sql",
    "40-impart_data.sql",
    "50-message_data.sql",
    "90-indexes.sql",
    "91-core-runtime.sql",
    "95-triggers.sql",
)


class ShippedSchemaFilesTests(unittest.TestCase):
    # 存玩家 ID 的列，与 infrastructure/database/id_migration.py 的清单一致。
    # 玩家 ID 是文本；任何一列仍是整数类型，写入时都会报 1265 Data truncated。
    ID_COLUMNS = ("user_id", "sect_owner", "partner_id", "group_id", "main_id", "active_id")
    NUMERIC_TYPES = {"bigint", "int", "integer", "mediumint", "smallint", "tinyint", "decimal"}
    COLUMN_PATTERN = re.compile(r"^\s*`(?P<column>[a-z_]+)`\s+(?P<type>[a-z]+)", re.IGNORECASE)

    def test_player_id_columns_are_text_in_every_create_table(self) -> None:
        offenders = []
        for name in FILES:
            table = None
            for line in (SHIPPED / name).read_text(encoding="utf-8").splitlines():
                create = re.match(r"CREATE TABLE IF NOT EXISTS `(?P<table>[^`]+)`", line)
                if create:
                    table = create.group("table")
                    continue
                match = self.COLUMN_PATTERN.match(line)
                if not match or table is None:
                    continue
                if match.group("column") in self.ID_COLUMNS and match.group("type").lower() in self.NUMERIC_TYPES:
                    offenders.append(f"{name}: {table}.{match.group('column')} {match.group('type')}")
        self.assertEqual(offenders, [], "以下存玩家 ID 的列仍是整数类型，应改为文本：" + "; ".join(offenders))

    def test_every_installer_file_is_shipped_and_identical(self) -> None:
        for name in FILES:
            with self.subTest(name=name):
                self.assertTrue((SOURCE / name).is_file(), f"源文件缺失: {name}")
                self.assertTrue((SHIPPED / name).is_file(), f"插件包内缺失: {name}")
                self.assertEqual(
                    (SHIPPED / name).read_bytes(),
                    (SOURCE / name).read_bytes(),
                    f"插件包内的 {name} 与已验证的版本不一致；请从源目录重新复制",
                )

    def test_shipped_directory_holds_nothing_else(self) -> None:
        shipped = {path.name for path in SHIPPED.glob("*.sql")}
        self.assertEqual(shipped, set(FILES))


if __name__ == "__main__":
    unittest.main()
