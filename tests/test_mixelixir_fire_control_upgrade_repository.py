import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.fire_control_upgrade_repository import MixelixirFireControlUpgradeSqlRepository
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_operations
from tests.test_db_backend import db_backend

# The authoritative player column set, from xiuxian2_handle.mix_elixir_infoconfigkey:
# the fire-control level lives in 丹药控火 and there is no 控火等级 column.  Building
# the fixture from this list is what keeps the repository's SQL honest.
REAL_PLAYER_FIELDS = (
    "收取时间",
    "收取等级",
    "灵田数量",
    "药材速度",
    "灵田傀儡",
    "丹药控火",
    "丹药耐药性",
    "炼丹记录",
    "炼丹经验",
)


class MixelixirFireControlUpgradeRepositoryTests(unittest.TestCase):
    pass