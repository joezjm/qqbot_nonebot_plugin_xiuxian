from __future__ import annotations

import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.application import ActivityApplication
from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity
from nonebot_plugin_xiuxian_2.features.activity.repository import ActivityRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class ActivityApplicationTest(unittest.TestCase):
    def test_execute_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                apply_activity(uow)
                OperationLedger().ensure_schema(uow)
            app = ActivityApplication(database)
            first = app.execute(operation_id="op-1", user_id="u")
            second = app.execute(operation_id="op-1", user_id="u")
            self.assertEqual(first.operation_id, second.operation_id)
            self.assertEqual("rejected", first.status)
            self.assertTrue(second.replayed)

    def test_reward_repositories_forward_operation_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                OperationLedger().ensure_schema(uow)
            application = ActivityApplication(database, repository=ActivityRepository(database))
            with (
                patch(
                    "nonebot_plugin_xiuxian_2.features.activity.service.claim_activity_tasks",
                    return_value=(True, "任务奖励"),
                ) as tasks,
                patch(
                    "nonebot_plugin_xiuxian_2.features.activity.service.claim_activity_pass_rewards",
                    return_value=(True, "战令奖励"),
                ) as pass_claim,
                patch(
                    "nonebot_plugin_xiuxian_2.features.activity.activity_boss.claim_boss_rewards",
                    return_value=(True, "首领奖励"),
                ) as boss,
                patch(
                    "nonebot_plugin_xiuxian_2.features.activity.service.claim_sign",
                    return_value=(True, "签到成功"),
                ) as sign,
            ):
                self.assertTrue(application.execute(
                    operation_id="activity:task-claim:u:1", user_id="u",
                    payload={"action": "claim_activity_tasks", "query": ""},
                ).ok)
                self.assertTrue(application.execute(
                    operation_id="activity:pass-claim:u:2", user_id="u",
                    payload={"action": "claim_activity_pass_rewards", "query": ""},
                ).ok)
                self.assertTrue(application.execute(
                    operation_id="activity:boss-claim:u:3", user_id="u",
                    payload={"action": "activity_boss.claim_boss_rewards", "query": "进度"},
                ).ok)
                self.assertTrue(application.execute(
                    operation_id="activity:sign:u:4", user_id="u",
                    payload={"action": "claim_sign"},
                ).ok)

            tasks.assert_called_once_with("u", "", "activity:task-claim:u:1", detailed_result=True)
            pass_claim.assert_called_once_with("u", "", "activity:pass-claim:u:2", detailed_result=True)
            boss.assert_called_once_with("u", "进度", "activity:boss-claim:u:3")
            sign.assert_called_once()
            self.assertEqual("u", sign.call_args.args[0])
            self.assertEqual("activity:sign:u:4", sign.call_args.args[1])
            self.assertTrue(sign.call_args.kwargs["detailed_result"])
            self.assertEqual(database, str(sign.call_args.kwargs["settlement_repository"].database))


    def test_point_shop_started_request_checks_identity_and_current_gate(self) -> None:
        from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
        from nonebot_plugin_xiuxian_2.features.activity import service

        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                OperationLedger().ensure_schema(uow)
                OperationLedger().begin(
                    uow,
                    "activity:point-shop:u:started",
                    "activity.claim_point_shop_item",
                    {"query": "補給", "user_id": "u"},
                )
            application = ActivityApplication(
                database, repository=ActivityRepository(database)
            )

            with (
                patch.object(service, "load_config", return_value={}) as load_config,
                patch.object(service, "activity_runtime_state", return_value={"ok": False, "reason": "活动已结束"}),
            ):
                for user_id, query in (("other", "補給"), ("u", "other")):
                    with self.subTest(user_id=user_id, query=query):
                        with self.assertRaises(OperationConflictError):
                            application.execute(
                                operation_id="activity:point-shop:u:started", user_id=user_id,
                                payload={"action": "claim_point_shop_item", "query": query},
                            )
                load_config.assert_not_called()
                outcome = application.execute(
                    operation_id="activity:point-shop:u:started",
                    user_id="u",
                    payload={"action": "claim_point_shop_item", "query": "補給"},
                )
                self.assertFalse(outcome.ok)
                self.assertEqual("activity_unavailable", outcome.data["reason"])
                self.assertEqual("活动已结束", outcome.message)
                load_config.assert_called_once()
                replay = application.execute(
                    operation_id="activity:point-shop:u:started", user_id="u",
                    payload={"action": "claim_point_shop_item", "query": "補給"},
                )
                self.assertTrue(replay.replayed)
                self.assertFalse(replay.ok)
                self.assertEqual(outcome.data, replay.data)
                load_config.assert_called_once()


    def test_sign_projection_failure_replays_with_a_stable_event_receipt(self) -> None:
        from nonebot_plugin_xiuxian_2.features.activity import service

        settlement = SimpleNamespace(
            get_result=lambda operation_id: SimpleNamespace(sign_days=3)
        )
        with (
            patch.object(service, "load_config", return_value={"festival_name": "测试活动"}),
            patch.object(
                service,
                "activity_runtime_state",
                return_value={"ok": True, "features": ["sign"], "stage_name": "签到"},
            ),
            patch.object(service, "today_str", return_value="2026-10-06"),
            patch.object(
                service,
                "record_activity_event",
                side_effect=[RuntimeError("projection unavailable"), []],
            ) as record_event,
        ):
            with self.assertRaisesRegex(RuntimeError, "projection unavailable"):
                service.claim_sign(
                    "u", "activity:sign:u:message-1", settlement_repository=settlement
                )
            ok, text = service.claim_sign(
                "u", "activity:sign:u:message-1", settlement_repository=settlement
            )

        self.assertTrue(ok)
        self.assertIn("累计签到：3 天", text)
        self.assertEqual(2, record_event.call_count)
        self.assertEqual(record_event.call_args_list[0], record_event.call_args_list[1])
        self.assertEqual("activity-sign:u:2026-10-06", record_event.call_args.kwargs["event_id"])
        self.assertIn("2026-10-06T12:00:00", record_event.call_args.kwargs["occurred_at"])


if __name__ == "__main__":
    unittest.main()
