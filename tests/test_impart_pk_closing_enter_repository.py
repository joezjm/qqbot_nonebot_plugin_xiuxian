import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.impart_pk.closing_enter_repository import ImpartClosingEnterSqlRepository
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import (
    apply_impart_pk_impart_operations,
    apply_impart_pk_impart_statistics,
    apply_impart_pk_operations,
    apply_impart_pk_player_operations,
)

class ImpartClosingEnterRepositoryTests(unittest.TestCase):
    pass