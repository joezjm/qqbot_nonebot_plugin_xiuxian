import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityClaimAllService,
)
from tests.test_db_backend import db_backend


class _FailStepWriteOnceService(ActivityClaimAllService):
    def __init__(self, database, failed_step):
        super().__init__(database)
        self.failed_step = failed_step
        self.failed = False

    def _complete_step(self, operation_id, step_name, ok, text):
        if step_name == self.failed_step and not self.failed:
            self.failed = True
            raise RuntimeError("step write failed")
        return super()._complete_step(operation_id, step_name, ok, text)


class ActivityClaimAllTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "activity.db"

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def _runners(calls, outcomes):
        runners = OrderedDict()
        for step_name in ActivityClaimAllService.step_names():
            def run(operation_id, current=step_name):
                calls.append((current, operation_id))
                outcome = outcomes[current]
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

            runners[step_name] = run
        return runners


    def test_production_handler_uses_message_bound_claim_all_operation(self):
        activity_root = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/activity'
        )
        command_source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/activity/presentation/activity_commands.py').read_text(encoding="utf-8")
        start = command_source.index("@activity_claim_cmd.handle")
        handler = command_source[start:command_source.index("@activity_tasks_cmd.handle", start)]
        self.assertIn('_activity_operation_id(event, "claim-all", user_id)', handler)

        service_source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/activity/service.py').read_text(encoding="utf-8")
        start = service_source.index("def claim_activity_rewards")
        claim_all = service_source[start:service_source.index("def _parse_shop_query", start)]
        self.assertIn("activity_claim_all_application.run(", claim_all)
        self.assertNotIn("_activity_claim_all_service().run(", claim_all)
        self.assertNotIn("claim_boss_rewards(uid)", claim_all)

    def test_activity_service_defers_claim_all_service_construction(self):
        from nonebot_plugin_xiuxian_2.features.activity import service

        self.assertIsNone(service._activity_claim_all_service_instance)


if __name__ == "__main__":
    unittest.main()
