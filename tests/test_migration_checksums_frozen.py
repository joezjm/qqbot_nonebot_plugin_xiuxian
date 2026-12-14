"""已发布迁移的校验和（apply 函数源码的 sha256）必须保持不变。

迁移一旦在业务库执行过，``schema_migrations`` 里就记下了当时的校验和；启动时的
``validate_applied`` 遇到不一致会拒绝启动。所以已发布迁移的函数体连注释都不能改
（改名、换措辞也不行），新结构只能追加新迁移。确实需要变更时，更新快照并在说明里
写清对已执行库的处理方式。
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.plugin import build_migrations

SNAPSHOT = Path(__file__).parent / "fixtures" / "migration_checksums.json"


class MigrationChecksumFrozenTests(unittest.TestCase):
    def test_published_checksums_match_the_snapshot(self) -> None:
        runner = build_migrations()
        migrations = getattr(runner, "migrations", runner)
        frozen = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        current = {migration.version: migration.checksum for migration in migrations}
        self.assertEqual(
            {
                version: checksum
                for version, checksum in current.items()
                if version not in frozen or frozen[version][1] != checksum
            },
            {},
            "已发布迁移的源码变了：已执行这些迁移的库会拒绝启动",
        )


if __name__ == "__main__":
    unittest.main()
