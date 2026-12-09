import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.love_sand_repository import LoveSandSqlRepository
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
    apply_impart_love_sand_operations,
    apply_impart_love_sand_player_statistics,
)
from tests.test_db_backend import db_backend


class LoveSandRepositoryTests(unittest.TestCase):

    pass