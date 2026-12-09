from __future__ import annotations

import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.plugin_backups.creation_repository import (
    _is_transient_data_file,
)
from nonebot_plugin_xiuxian_2.infrastructure.filesystem import game_resources as backup_module


class BackupSelectionTests(unittest.TestCase):

    def test_full_backup_excludes_transient_databases(self) -> None:
        data_dir = Path("/tmp/data/xiuxian")
        self.assertTrue(
            _is_transient_data_file(
                data_dir / "activity" / "activity.db",
                data_dir,
            )
        )
        self.assertTrue(
            _is_transient_data_file(data_dir / "message.db", data_dir)
        )
        self.assertTrue(
            _is_transient_data_file(
                data_dir / "activity" / "activity.db-wal",
                data_dir,
            )
        )
        self.assertTrue(
            _is_transient_data_file(data_dir / "message.db-shm", data_dir)
        )
        self.assertTrue(
            _is_transient_data_file(
                data_dir / ".message.db.d13db9f1ee124b2ebc206303aa09bd8e.migrating",
                data_dir,
            )
        )
        self.assertFalse(
            _is_transient_data_file(data_dir / "player.db", data_dir)
        )


if __name__ == "__main__":
    unittest.main()
