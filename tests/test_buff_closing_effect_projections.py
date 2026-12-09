import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.buff.closing_statistics import ClosingStatisticsRepository
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_closing_effects_player
from nonebot_plugin_xiuxian_2.compatibility.buff_closing_effects import log_closing_event_once


class ClosingEffectProjectionTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
