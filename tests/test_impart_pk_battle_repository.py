import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.impart_pk.battle_repository import ImpartBattleBatchSqlRepository
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_exact_crystal_balances
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import (
    apply_impart_pk_impart_operations,
    apply_impart_pk_player_operations,
)

class ImpartBattleRepositoryTests(unittest.TestCase):
    pass