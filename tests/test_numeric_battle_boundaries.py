from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from tests.test_world_boss_battle_settlement import create_databases, settle
from nonebot_plugin_xiuxian_2.features.boss.battle_repository import WorldBossBattleSettlementSqlRepository
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_settlement, apply_boss_player_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.boss.transaction_service import WorldBossBattleSettlementService


class NumericBossBattleTests(unittest.TestCase):
    pass
