from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.plugin_backups import (
    InvalidPluginBackupArchive,
    PluginBackupRestoreApplication,
    PluginBackupRestoreRepository,
)
from nonebot_plugin_xiuxian_2.features.plugin_backups import restore_repository


PLUGIN_ROOT = "src/plugins/nonebot_plugin_xiuxian_2"
ARCHIVE_NAME = "backup_20261006_010203_v2.0.0.zip"


class FakeRestoreRuntime:
    def __init__(self) -> None:
        self.restored: list[tuple[str, Path, Path]] = []
        self.reloaded: list[list[str]] = []
        self.fail_database_restore = False

    def plugin_backup_sqlite_database_names(self) -> list[str]:
        return ["xiuxian.db", "player.db"]

    def restore_plugin_backup_database(
        self, source: Path, target: Path, database_name: str
    ) -> None:
        self.restored.append((database_name, source, target))
        if self.fail_database_restore:
            raise RuntimeError("database restore failed")
        target.write_bytes(source.read_bytes())

    def after_plugin_backup_restore(self, database_names: list[str]) -> None:
        self.reloaded.append(database_names)


class PluginBackupRestoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="plugin-backup-restore-test-")
        self.root = Path(self.temp.name)
        self.backups = self.root / "backups"
        self.backups.mkdir()
        self.data_root = self.root / "configured-data"
        self.plugin_root = self.root / "configured-plugin"
        self.stage_root = self.root / "staging"
        self.stage_root.mkdir()
        self.version_file = self.data_root / "xiuxian" / "version.txt"
        self.runtime = FakeRestoreRuntime()
        self.repository = PluginBackupRestoreRepository(
            self.backups,
            self.data_root,
            self.plugin_root,
            temporary_directory=self.stage_root,
        )
        self.application = PluginBackupRestoreApplication(
            self.repository,
            self.runtime,
            self.version_file,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_archive(self, filename: str = ARCHIVE_NAME, *, include_database=True) -> Path:
        archive_path = self.backups / filename
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("data/xiuxian/state.json", b'{"state":"restored"}')
            if include_database:
                archive.writestr("data/xiuxian/player.db", b"sqlite-snapshot")
                archive.writestr("data/xiuxian/player.db-wal", b"stale-sidecar")
            archive.writestr(f"{PLUGIN_ROOT}/entry.py", b"restored plugin")
        return archive_path


    def test_archive_must_contain_supported_payload_and_be_a_valid_zip(self) -> None:
        unsupported = self.backups / "other.zip"
        with zipfile.ZipFile(unsupported, "w") as archive:
            archive.writestr("elsewhere/file.txt", b"no")
        corrupt = self.backups / "broken.zip"
        corrupt.write_bytes(b"not a zip")

        for filename in (unsupported.name, corrupt.name):
            with self.subTest(filename=filename):
                success, message = self.application.restore_backup(filename)
                self.assertFalse(success)
                self.assertIn("恢复备份失败", message)
        self.assertFalse(self.version_file.exists())
        self.assertEqual(list(self.stage_root.iterdir()), [])


    def test_disk_preflight_accounts_for_staging_and_target_copies(self) -> None:
        info = zipfile.ZipInfo("data/xiuxian/state.bin")
        info.file_size = 40 * 1024 * 1024
        with patch.object(
            restore_repository.shutil,
            "disk_usage",
            return_value=SimpleNamespace(free=128 * 1024 * 1024),
        ):
            with self.assertRaisesRegex(InvalidPluginBackupArchive, "磁盘空间不足"):
                self.repository._validate_disk_capacity(
                    [(info, info.filename)],
                    info.file_size,
                    self.stage_root,
                    set(),
                )


if __name__ == "__main__":
    unittest.main()
