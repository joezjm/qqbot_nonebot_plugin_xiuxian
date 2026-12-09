from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.daily_fortune.application import DailyFortuneApplication
from nonebot_plugin_xiuxian_2.features.daily_fortune.migrations import apply_daily_fortune
from nonebot_plugin_xiuxian_2.features.daily_fortune.web import blueprint


class DailyFortuneAdapterTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
