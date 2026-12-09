from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication


class _Clock:
    def now(self):
        return datetime(2026, 9, 27, 5, 30, tzinfo=timezone.utc)


if __name__ == "__main__":
    unittest.main()
