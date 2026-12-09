from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.tianti_training.profile_persistence import upsert_tianti_profile


class TiantiProfilePersistenceTests(unittest.TestCase):


    def test_upsert_rejects_unknown_database_alias(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with DatabaseUnitOfWork(Path(directory) / "player.db") as uow:
                with self.assertRaisesRegex(ValueError, "database alias"):
                    upsert_tianti_profile(
                        uow, "u", ("tianti_hp",), {"tianti_hp": 1}, database_alias="other"
                    )


if __name__ == "__main__":
    unittest.main()
