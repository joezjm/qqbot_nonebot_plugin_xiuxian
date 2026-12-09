"""Live sect-directory projections avoid per-sect financial/member reads."""
from __future__ import annotations

import asyncio
from pathlib import Path
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from nonebot_plugin_xiuxian_2.core.numeric import bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_sect_read_stage import ROOT, Finished, load


class SectDirectoryReadStageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "sect.db"
        with DatabaseUnitOfWork(self.database) as uow:
            # No primary keys: exercise supported legacy duplicate identities.
            uow.execute("SELECT 1"
)
            uow.execute("SELECT 1"
)
            uow.execute("CREATE INDEX member_sect ON user_xiuxian(sect_id)")
            uow.execute("CREATE INDEX member_user ON user_xiuxian(user_id)")
            uow.execute("INSERT INTO sects VALUES(1,'Sect',0,'owner',0,1,'invalid',1.5,1e30)")
            uow.execute("INSERT INTO user_xiuxian VALUES('owner','Owner',1,'invalid',0)")
            uow.execute("SELECT 1"
)
        self.app = SectApplication(self.database)
        self.helpers = load(ROOT / "sect_member_utils.py", {
            "get_sect_member_limit", "sect_join_display_status", "can_join_sect",
        }, {"sect_application": self.app})

    def snapshot(self):
        with mysql_client.connect(self.database) as connection:
            return tuple(connection.iterdump())

    def status(self, row):
        return self.helpers["sect_join_display_status"](
            row if row["sect_id"] is not None else None, row["member_count"])

    def run_directory(self):
        async def finish():
            raise Finished

        sender = AsyncMock()
        namespace = {
            "assign_bot": AsyncMock(return_value=(SimpleNamespace(self_id="bot"), None)),
            "sect_application": self.app,
            "sect_join_display_status": self.helpers["sect_join_display_status"],
            "number_to": str,
            "send_msg_handler": sender,
            "sect_list": SimpleNamespace(finish=finish),
        }
        load(ROOT / "presentation/sect_commands.py", {"sect_list_"}, namespace)
        with self.assertRaises(Finished):
            asyncio.run(namespace["sect_list_"](SimpleNamespace(self_id="bot"), None))
        self.assertEqual("宗门列表", sender.call_args.args[2])
        return sender.call_args.args[4]


