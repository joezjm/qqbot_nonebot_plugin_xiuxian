"""过期票据清理任务：manifest 登记、处理函数、每日循环与启停接线。"""

from __future__ import annotations

import asyncio
import unittest
from datetime import datetime
from unittest.mock import Mock

from nonebot_plugin_xiuxian_2.features.player_web.jobs import (
    CLEANUP_JOB_ID,
    cleanup_job_handler,
    daily_cleanup_loop,
    seconds_until_next_run,
)
from nonebot_plugin_xiuxian_2.features.player_web.manifest import FEATURE


class ManifestTests(unittest.TestCase):
    def test_job_and_command_are_declared(self) -> None:
        [job] = FEATURE.jobs
        self.assertEqual(job.id, CLEANUP_JOB_ID)
        self.assertEqual(job.id, "player_web.ticket_cleanup")
        self.assertEqual(job.concurrency_policy, "skip")
        self.assertEqual(job.schedule, "daily:04:30")
        self.assertEqual([(c.name, c.permission) for c in FEATURE.commands], [("网页", "user")])

    def test_handler_runs_cleanup_on_the_current_application(self) -> None:
        application = Mock()
        application.cleanup_expired_tickets.return_value = 7
        handler = cleanup_job_handler(lambda: application)
        self.assertEqual(handler(scheduled_at="manual"), 7)
        self.assertEqual(handler(), 7)
        self.assertEqual(application.cleanup_expired_tickets.call_count, 2)


class ScheduleTests(unittest.TestCase):
    def test_next_run_is_today_or_tomorrow_at_0430(self) -> None:
        self.assertEqual(seconds_until_next_run(datetime(2026, 12, 29, 4, 0)), 1800)
        self.assertEqual(seconds_until_next_run(datetime(2026, 12, 29, 4, 30)), 86400)
        self.assertEqual(seconds_until_next_run(datetime(2026, 12, 31, 23, 30)), 5 * 3600)

    def test_loop_runs_daily_and_survives_failures(self) -> None:
        sleeps: list[float] = []
        calls: list[int] = []

        async def sleep(seconds):
            sleeps.append(seconds)

        async def in_thread(function):
            return function()

        def cleanup():
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("db down")
            return 3

        with self.assertLogs("nonebot_plugin_xiuxian_2.features.player_web.jobs", level="ERROR") as logs:
            asyncio.run(
                daily_cleanup_loop(
                    cleanup, now=lambda: datetime(2026, 12, 29, 4, 0), sleep=sleep, run_in_thread=in_thread, max_runs=2
                )
            )
        self.assertEqual(sleeps, [1800, 1800])
        self.assertEqual(len(calls), 2)
        self.assertIn("明日重试", logs.output[0])

    def test_loop_cancellation_propagates(self) -> None:
        async def run():
            task = asyncio.create_task(daily_cleanup_loop(lambda: 0))
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        asyncio.run(run())


class LifecycleTests(unittest.TestCase):
    def test_startup_creates_and_shutdown_cancels_the_cleanup_task(self) -> None:
        import nonebot

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()
        from nonebot_plugin_xiuxian_2.adapters.player_web import server

        async def run():
            server.start_cleanup_task()
            task = server._cleanup_task
            self.assertIsNotNone(task)
            server.start_cleanup_task()
            self.assertIs(server._cleanup_task, task)
            await server.stop_cleanup_task()
            self.assertTrue(task.cancelled())
            self.assertIsNone(server._cleanup_task)
            await server.stop_cleanup_task()

        asyncio.run(run())

    def test_plugin_binds_the_manifest_job(self) -> None:
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2" / "plugin.py").read_text(
            encoding="utf-8"
        )
        start = source.index("elif feature.key == PLAYER_WEB_FEATURE.key:")
        block = source[start : source.index("else:", start)]
        self.assertIn("cleanup_job_handler", block)
        self.assertIn("from .adapters.player_web.runtime import application", block)


if __name__ == "__main__":
    unittest.main()
