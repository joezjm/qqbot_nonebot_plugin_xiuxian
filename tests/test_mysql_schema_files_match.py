"""The schema files the installers ship must be the verified ones.

``docs-bk/database-info/mysql-db`` is where the schema is generated and verified;
``nonebot_plugin_xiuxian_2/infrastructure/database/schema`` is the copy that travels
with the plugin (release archive, Docker plugin package, deployment).  The two
must stay identical, or an installation would create tables that do not match
what the code was verified against.
"""

from __future__ import annotations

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
