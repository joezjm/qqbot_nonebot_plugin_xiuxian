import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.buff.stone_training_repository import StoneTrainingSqlRepository
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_stone_training_operations
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class StoneTrainingRepositoryTests(unittest.TestCase):
    pass
