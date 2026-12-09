import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.impart_pk.training_repository import ImpartTrainingSqlRepository
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import (
    apply_impart_pk_impart_operations,
    apply_impart_pk_operations,
    apply_impart_pk_player_operations,
)

class ImpartTrainingRepositoryTests(unittest.TestCase):
    pass
