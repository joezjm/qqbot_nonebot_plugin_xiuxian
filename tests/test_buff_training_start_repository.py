import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_normal_training_game
from nonebot_plugin_xiuxian_2.features.buff.training_start_repository import NormalTrainingStartSqlRepository
from tests.test_db_backend import db_backend


class NormalTrainingStartRepositoryTests(unittest.TestCase):
    pass
