import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_realm_changes
from nonebot_plugin_xiuxian_2.features.admin_asset.root_repository import AdminRootChangeSqlRepository
from tests.test_db_backend import db_backend


class AdminRootChangeRepositoryTests(unittest.TestCase):
    pass
