import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.buff.rename_repository import BlessedSpotRenameSqlRepository
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_blessed_spot_operations
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class BlessedSpotRenameRepositoryTests(unittest.TestCase):
    pass