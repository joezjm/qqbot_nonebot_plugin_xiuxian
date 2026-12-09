from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.compensation import migrations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, Migration


class CompensationMigratedSnapshotTests(unittest.TestCase):
    def test_published_snapshot_migration_checksums_remain_unchanged(self) -> None:
        # Frozen from the develop baseline before relocating the snapshots.
        expected = (
            ("005", migrations.apply_compensation_definition_schema,
             "7e2b9fd45bfedbbcfc727f38f07de4843f36ac39a56a78efb0400608e33fb77c"),
            ("006", migrations.apply_compensation_reward_catalog_schema,
             "59e9c0f771ba09c8edfe8acae7aeeca3b2af293639025815e075d029441bbc34"),
            ("007", migrations.apply_compensation_invitation_snapshot_migration,
             "28ffcedc231dbbc8cd066f129b1473ec5a563db940589aedff8048de16c999e4"),
        )
        for suffix, callback, checksum in expected:
            version = "legacy.compensation." + suffix
            with self.subTest(version=version):
                migration = Migration(version, version.replace(".", "_") + "_migrations", callback)
                self.assertEqual(migration.checksum, checksum)


if __name__ == "__main__":
    unittest.main()
