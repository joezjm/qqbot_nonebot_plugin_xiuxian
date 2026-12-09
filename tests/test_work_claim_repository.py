import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.work.claim_repository import WorkClaimSqlRepository
from nonebot_plugin_xiuxian_2.features.work.migrations import (
    apply_work_abort_cleanup,
    apply_work_claim_operations,
    apply_work_offer_snapshots,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


