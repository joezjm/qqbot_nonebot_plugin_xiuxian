from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

from nonebot_plugin_xiuxian_2.compatibility.sign_in_effects import LegacySignInEffects
from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.features.sign_in.migrations import apply_sign_in
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class FixedRandom:
    @staticmethod
    def randint(lower: int, upper: int) -> int:
        return lower


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 13, tzinfo=timezone.utc)


class LegacySignInEffectsTests(unittest.TestCase):
    pass