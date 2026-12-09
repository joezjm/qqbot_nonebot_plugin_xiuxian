from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot


nonebot.init()

from nonebot_plugin_xiuxian_2.paths import configure_paths
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.message_store import apply_message_store_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import message_archive as message_db


def _create_legacy_database(path: Path, value: str = "legacy") -> None:
    connection = mysql_client.connect(path)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE records (value TEXT NOT NULL)")
        connection.execute("INSERT INTO records (value) VALUES (?)", (value,))
        connection.commit()
    finally:
        connection.close()


class MessageDatabaseMigrationTests(unittest.TestCase):
    pass