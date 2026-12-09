"""Catalog projections share a read stage; real settlements still recheck SQL state."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_secbuff
from tests.sect_fixtures import migrate_sect
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from tests.test_sect_read_stage import Finished, load


ROOT = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect'


