from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.entertainment.migrations import apply_entertainment, apply_entertainment_newapi
from nonebot_plugin_xiuxian_2.features.entertainment.newapi_policy import MAX_ACCOUNT_LIST_FILE_BYTES
from tests.entertainment_newapi_fixtures import migrate_newapi_state


class EntertainmentNewApiMigrationTests(unittest.TestCase):
    pass