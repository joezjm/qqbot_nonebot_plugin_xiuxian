from __future__ import annotations

import asyncio
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import nonebot
from nonebot.exception import FinishedException

from nonebot_plugin_xiuxian_2.features.mixelixir.application import MixelixirApplication
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import (
    apply_mixelixir_refine_claim,
    apply_mixelixir_refine_claim_player,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


class MixelixirRefineClaimBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()


if __name__ == "__main__":
    unittest.main()
