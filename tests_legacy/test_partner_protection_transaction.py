from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    PartnerProtectionService,
    db_backend as protection_db_backend,
)
from tests.test_db_backend import db_backend


class PartnerProtectionTransactionTests(unittest.TestCase):
    def test_partner_facade_defers_protection_service_construction(self):
        from nonebot_plugin_xiuxian_2.features.buff.presentation import partner

        self.assertIsNone(partner._partner_protection_service_instance)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.player = Path(self.temp.name) / "player.db"
        self.service = PartnerProtectionService(self.player)

    def tearDown(self):
        self.temp.cleanup()


    def test_status_read_does_not_initialize_on_existing_database_open_failure(self):
        with db_backend.transaction(self.player) as conn:
            PartnerProtectionService.ensure_schema(conn)
        for error in (
            db_backend.OperationalError("unable to open database file"),
            db_backend.OperationalError("database is locked"),
            PermissionError("permission denied"),
        ):
            with (
                self.subTest(error=str(error)),
                patch.object(protection_db_backend, "connect_readonly", side_effect=error),
                patch.object(protection_db_backend, "transaction") as writer,
            ):
                with self.assertRaises(type(error)) as caught:
                    self.service.get_status("a")
                self.assertIs(error, caught.exception)
                writer.assert_not_called()

    def test_status_read_does_not_initialize_or_hide_unrelated_query_failure(self):
        for message in (
            "database is locked", "database disk image is malformed",
            "not authorized", "no such column: user_id", "no such table: other",
        ):
            error = db_backend.OperationalError(message)
            reader = Mock()
            reader.execute.side_effect = error
            with (
                self.subTest(error=message),
                patch.object(protection_db_backend, "connect_readonly", return_value=reader),
                patch.object(protection_db_backend, "transaction") as writer,
            ):
                with self.assertRaises(db_backend.OperationalError) as caught:
                    self.service.get_status("a")
                self.assertIs(error, caught.exception)
                reader.close.assert_called_once_with()
                writer.assert_not_called()


    def test_rejects_invalid_status_values(self):
        for expected, target in (("unknown", "on"), ("off", "unknown")):
            with self.subTest(expected=expected, target=target):
                with self.assertRaises(ValueError):
                    self.service.set_status("op", "a", expected, target)


if __name__ == "__main__":
    unittest.main()
