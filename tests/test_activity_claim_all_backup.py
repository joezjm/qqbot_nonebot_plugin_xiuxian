from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import apply_activity_claim_all
from nonebot_plugin_xiuxian_2.infrastructure.database import BackupService, DatabaseCatalog, DatabaseUnitOfWork


class ActivityClaimAllBackupTests(unittest.TestCase):
    @staticmethod
    def _catalog(root: Path) -> DatabaseCatalog:
        return DatabaseCatalog.from_paths({key: root / f"{key}.db" for key in DatabaseCatalog.KEYS})


if __name__ == "__main__":
    unittest.main()
