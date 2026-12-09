from __future__ import annotations

from tests import mysql_client
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot.exception import FinishedException, PausedException, RejectedException
from nonebot_plugin_xiuxian_2.core.errors import DomainError, OperationConflictError
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply, guard_command
from nonebot_plugin_xiuxian_2.features.pet.presentation.failure_reply import guard_pet_handler
from tests import test_partner_cultivation_application as _partner
from nonebot_plugin_xiuxian_2.features.impart.repository import ImpartRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class ImpartInitializationTests(unittest.TestCase):
    pass


class PartnerReasonTests(unittest.TestCase):
    setUp = _partner.PartnerCultivationApplicationTests.setUp
    tearDown = _partner.PartnerCultivationApplicationTests.tearDown
    apply = _partner.PartnerCultivationApplicationTests.apply
    state = _partner.PartnerCultivationApplicationTests.state


class FailureReplyTests(unittest.IsolatedAsyncioTestCase):
    async def test_known_codes_are_distinct_without_sending_exception_text(self):
        missing = failure_reply("喂食", DomainError("pet_missing", "SELECT /secret.db"))
        item = failure_reply("喂食", DomainError("item_missing", "SELECT /secret.db"))
        self.assertNotEqual(missing, item)
        self.assertNotIn("SELECT", missing + item)
        conflict = failure_reply("双修", OperationConflictError("private", "x"))
        self.assertIn("操作号", conflict)
        self.assertNotIn("处理中", conflict)

    async def test_framework_control_flow_propagates_for_both_guards(self):
        for guard in (guard_command, guard_pet_handler):
            for control in (FinishedException, PausedException, RejectedException):
                calls = []
                async def send(*args):
                    calls.append(args)
                @guard("双修", send=send)
                async def handler(bot, event):
                    raise control
                with self.assertRaises(control):
                    await handler(None, None)
                self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
