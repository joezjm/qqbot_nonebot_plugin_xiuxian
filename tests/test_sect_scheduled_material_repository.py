from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_scheduled_materials
from nonebot_plugin_xiuxian_2.features.sect.scheduled_material_repository import SectScheduledMaterialSqlRepository
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
