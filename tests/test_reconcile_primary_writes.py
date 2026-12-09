from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    OperationLedger,
    OutboxStore,
    ReconcileService,
)


class ReconcilePrimaryWriteTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
