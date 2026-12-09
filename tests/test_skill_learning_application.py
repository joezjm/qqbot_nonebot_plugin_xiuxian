from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_skill_learning
from nonebot_plugin_xiuxian_2.features.back.skill_learning_application import SkillLearningApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


if __name__ == "__main__":
    unittest.main()
