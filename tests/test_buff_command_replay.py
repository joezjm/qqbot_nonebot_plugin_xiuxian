"""Frozen business receipts survive old application hashes and interrupted finish."""
from __future__ import annotations

import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.ledger import request_hash
from tests.test_blessed_spot_schema_ownership import Pair


class BuffCommandReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pair = Pair(Path(self.temp.name)).migrate().seed(stone=1000)
        self.app = BuffApplication(self.pair.game, self.pair.player)

    def training(self, operation="training", **changes):
        request = dict(requested_stone=100, expected_exp=100, expected_stone=1000, exp_cap=1000, power_multiplier=2.0)
        request.update(changes)
        return self.app.stone_training(operation_id=operation, user_id="u", **request)


if __name__ == "__main__":
    unittest.main()
