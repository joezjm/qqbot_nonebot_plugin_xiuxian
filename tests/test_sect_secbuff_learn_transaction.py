from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectSecBuffLearnService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_secondary_buff_learn import (
    SectSecBuffLearnService as CompatibilitySectSecBuffLearnService,
)
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
