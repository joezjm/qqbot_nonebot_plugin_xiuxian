from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.info.activity_application import PlayerActivityApplication
from nonebot_plugin_xiuxian_2.features.info.activity_repository import PlayerActivitySqlRepository


class _Clock:
    def now(self):
        return datetime(2026, 10, 1, 4, 30, tzinfo=timezone.utc)


class PlayerActivityApplicationTest(unittest.TestCase):
    pass