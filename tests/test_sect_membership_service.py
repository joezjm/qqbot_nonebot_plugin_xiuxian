from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectMembershipService,
)
from tests.test_db_backend import db_backend


def test_sect_facade_does_not_wire_the_legacy_membership_service():
    sect = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.sect.presentation.sect_commands"
    )
    assert not hasattr(sect, "_sect_membership_service")
    assert not hasattr(sect, "_sect_membership_service_instance")


class SectMembershipServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s)", (1, "青云宗", "owner"))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s)", (2, "天音寺", "other"))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)", ("owner", 1, 0, "旧宗主"))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)", ("member", 1, 3, "新宗主"))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)", ("other", 2, 0, "外宗主"))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
