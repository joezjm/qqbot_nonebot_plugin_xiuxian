from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from scripts.audit_dufang_storage import audit_data_dir
from nonebot_plugin_xiuxian_2.infrastructure.database.backup_capacity import backup_reserve_bytes


class DufangStorageAuditTests(unittest.TestCase):

    def test_missing_data_directory_is_not_created(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dufang-storage-missing-") as temp_dir:
            missing = Path(temp_dir) / "not-created"
            report = audit_data_dir(missing)
            self.assertFalse(missing.exists())
            self.assertTrue(all(not item["exists"] for item in report["files"]))
            self.assertEqual(report["backup_capacity"]["minimum_sqlite_backup_estimate_bytes"], 0)
            self.assertFalse(report["backup_capacity"]["estimate_complete"])
            self.assertFalse(report["backup_capacity"]["capacity_estimate_sufficient"])

    def test_unreadable_database_fails_closed_for_backup_capacity(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dufang-storage-corrupt-") as temp_dir:
            root = Path(temp_dir) / "xiuxian"
            root.mkdir()
            (root / "xiuxian.db").write_bytes(b"not a sqlite database")
            with mysql_client.connect(root / "player.db"):
                pass

            report = audit_data_dir(root)

            files = {item["key"]: item for item in report["files"]}
            self.assertEqual(files["game_db"]["status"], "unreadable")
            self.assertFalse(report["backup_capacity"]["estimate_complete"])
            self.assertFalse(report["backup_capacity"]["capacity_estimate_sufficient"])


if __name__ == "__main__":
    unittest.main()
