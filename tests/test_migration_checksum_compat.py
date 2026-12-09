from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.bootstrap import LifecyclePhase, build_runtime_context
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank, apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.paths import configure_paths, get_paths
from nonebot_plugin_xiuxian_2.plugin import build_migrations, shutdown, startup
from tests.bootstrap import copy_static_data


_BANK_003_ORIGINAL_CHECKSUM = "2f47b238159b04b6305e542e90b7f718b7e6bbcd131cd5ad7ccead41edf8d3b3"


class MigrationChecksumCompatibilityTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
