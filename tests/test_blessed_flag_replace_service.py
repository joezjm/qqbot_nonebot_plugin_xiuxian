from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.back.transaction_service import (
    BlessedFlagReplaceService,
)
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
