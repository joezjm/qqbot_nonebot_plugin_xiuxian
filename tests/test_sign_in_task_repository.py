from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sign_in.tasks import SignInTaskRepository
from nonebot_plugin_xiuxian_2.features.sign_in.migrations import apply_sign_in_tasks
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class SignInTaskRepositoryTests(unittest.TestCase):

    def test_invalid_amount_is_rejected_by_effects(self):
        from nonebot_plugin_xiuxian_2.features.sign_in.task_effects import ApplicationSignInTaskEffects

        effects = ApplicationSignInTaskEffects.__new__(ApplicationSignInTaskEffects)
        with self.assertRaises(ValueError):
            effects.record(user_id="u1", operation_id="s1", amount=2)


if __name__ == "__main__":
    unittest.main()
