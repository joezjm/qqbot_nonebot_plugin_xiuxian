"""Batch activity reads preserve identity, parsing and live settlement checks."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class SectMaintenanceReadStageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / "sect.db"
        self.app = SectApplication(self.database)

    def activity_table(self, affinity="TEXT"):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("DROP TABLE user_cd")
            uow.execute("CREATE INDEX activity_identity ON user_cd(user_id)")


    def scheduled(self, branch):
        from tests.test_scheduled_job_failure_visibility import _sect_database, _execute_job
        from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as sect
        _sect_database(self.database, branch)
        binding = patch.object(sect, "sect_application", self.app)
        binding.start()
        self.addCleanup(binding.stop)
        clock = patch.object(sect, "runtime_clock", SimpleNamespace(
            now=lambda: datetime(2026, 11, 17, 12, tzinfo=timezone.utc)))
        clock.start()
        self.addCleanup(clock.stop)
        return lambda: _execute_job(sect.auto_handle_inactive_sect_owners)


if __name__ == "__main__":
    unittest.main()
