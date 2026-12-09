import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.name_refresh_repository import SectNameRefreshSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

