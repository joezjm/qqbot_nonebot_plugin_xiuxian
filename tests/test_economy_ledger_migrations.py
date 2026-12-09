from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.economy_ledger.migrations import apply_economy_ledger_read_indexes


class EconomyLedgerMigrationTest(unittest.TestCase):
    pass