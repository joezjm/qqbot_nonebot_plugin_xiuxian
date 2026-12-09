from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.base import season_rank_service
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import (
    process_read_cache,
)
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
