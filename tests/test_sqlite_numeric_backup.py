from __future__ import annotations

from tests import mysql_client
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from nonebot_plugin_xiuxian_2.core.numeric import register_numeric_functions
from nonebot_plugin_xiuxian_2.infrastructure.database import BackupService, DatabaseCatalog
from nonebot_plugin_xiuxian_2.infrastructure.filesystem import game_resources as updater


class NumericBackupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="numeric-backup-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source ? #" / "xiuxian.db"
        self.source.parent.mkdir()
        self.target = self.root / "target.db"
        self.manager = updater.UpdateManager.__new__(updater.UpdateManager)
        with closing(mysql_client.connect(self.source)) as connection:
            register_numeric_functions(connection)
            connection.executescript("SELECT 1"


)
            connection.executemany(
                "INSERT INTO user_xiuxian VALUES (?, ?, ?)",
                [("a", "9", "99999999999999999999999999999999999"),
                 ("b", "10000000000000000000000000000000001", "10"),
                 ("c", "10000000000000000000000000000000000", "2"),
                 ("d", "-11", "-3")],
            )
            connection.executemany("INSERT INTO numeric_keys VALUES (?)", [("2",), ("10",), ("-1",)])
            connection.commit()
        self.original = self.source.read_bytes()

    def projection(self, path):
        with closing(mysql_client.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as connection:
            register_numeric_functions(connection)
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            return {
                "schema": connection.execute(
                    "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name"
                ).fetchall(),
                "players": connection.execute("SELECT * FROM user_xiuxian ORDER BY user_id").fetchall(),
                "ranking": connection.execute(
                    "SELECT user_id FROM user_xiuxian INDEXED BY idx_user_xiuxian_exp_numeric_rank "
                    "ORDER BY xiuxian_int_text(exp) COLLATE xiuxian_integer DESC,user_id"
                ).fetchall(),
                "keys": connection.execute("SELECT * FROM numeric_keys ORDER BY value").fetchall(),
                "audit": connection.execute("SELECT * FROM audit ORDER BY rowid").fetchall(),
            }

    def assert_preserved(self):
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(self.projection(self.source), self.projection(self.target))
        self.assertEqual(self.projection(self.target)["ranking"], [("b",), ("c",), ("a",), ("d",)])

    def recovery_dump(self):
        with closing(mysql_client.connect(self.source)) as connection:
            register_numeric_functions(connection)
            return "\n".join(connection.iterdump())

    def cli_extract(self, *args, **kwargs):
        self.assertIn("-readonly", args[0])
        self.assertIn(str(self.source), args[0])
        kwargs["stdout"].write(self.recovery_dump())
        return subprocess.CompletedProcess(args[0], 0, stderr="")


if __name__ == "__main__":
    unittest.main()
