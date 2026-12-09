from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_permanent_atk_item
from nonebot_plugin_xiuxian_2.features.back.permanent_atk_item_application import (
    PermanentAtkItemApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
