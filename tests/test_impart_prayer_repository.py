import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.application import ImpartApplication
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_prayer_operations, apply_impart_prayer_player_statistics
from tests.test_db_backend import db_backend


class ImpartPrayerRepositoryTests(unittest.TestCase):
    pass