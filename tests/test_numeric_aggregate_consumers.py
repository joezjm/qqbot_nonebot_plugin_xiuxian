from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.features.economy_ledger.repository import EconomyLedgerSqlRepository
from nonebot_plugin_xiuxian_2.features.activity.read_model_repository import ActivityReadModelSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.economy_ledger.contribution_flow import ContributionFlowApplication
from nonebot_plugin_xiuxian_2.features.puppet.field_view import PuppetFieldApplication
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import bind_sqlite_param


class NumericAggregateConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'game.db'


