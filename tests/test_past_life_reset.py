from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.past_life.past_life_state import (
    INTEGER_FIELDS,
    PAST_LIFE_FIELDS,
    encode_field,
    new_default_state,
    normalize_state,
)
from nonebot_plugin_xiuxian_2.features.past_life.transaction_service import (
    PastLifeResetService,
)
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
