"""过期票据清理：每天一次，删除过期超过 1 天的票据，分批 1000 行、每批独立事务。

- ``player_web.ticket_cleanup`` 是 manifest 中的任务 ID，``plugin.ensure_jobs`` 绑定
  :func:`cleanup_job_handler`，管理端 / CLI 可手动执行；
- 每日自动执行由 :func:`daily_cleanup_loop` 负责（与 ``void_realm`` 的自有 worker 相同做法），
  在玩家端启动钩子中创建、停止钩子中取消；不走 APScheduler 兼容层。
- 同一进程内清理互斥，正在执行时新一轮直接跳过（``concurrency_policy=skip``）。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable

logger = logging.getLogger(__name__)

CLEANUP_JOB_ID = "player_web.ticket_cleanup"
CLEANUP_HOUR = 4
CLEANUP_MINUTE = 30
CLEANUP_SCHEDULE = f"daily:{CLEANUP_HOUR:02d}:{CLEANUP_MINUTE:02d}"


def run_ticket_cleanup(application: Any) -> int:
    return int(application.cleanup_expired_tickets())


def cleanup_job_handler(application_provider: Callable[[], Any]) -> Callable[..., int]:
    """manifest 任务的处理函数；``scheduled_at`` 只用于幂等键，清理本身按当前时间计算。"""

    def handler(scheduled_at: str | None = None) -> int:
        return run_ticket_cleanup(application_provider())

    handler.__name__ = "player_web_ticket_cleanup"
    handler.__qualname__ = handler.__name__
    return handler


def seconds_until_next_run(now: datetime, hour: int = CLEANUP_HOUR, minute: int = CLEANUP_MINUTE) -> float:
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def daily_cleanup_loop(
    cleanup: Callable[[], int],
    *,
    now: Callable[[], datetime] = datetime.now,
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    run_in_thread: Callable[..., Awaitable[Any]] = asyncio.to_thread,
    max_runs: int | None = None,
) -> None:
    """每天 04:30（本地时间）在线程中执行一次 ``cleanup``；失败只记日志，次日照常执行。"""
    runs = 0
    while max_runs is None or runs < max_runs:
        await sleep(seconds_until_next_run(now()))
        runs += 1
        try:
            await run_in_thread(cleanup)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[玩家网页] 清理过期票据失败，明日重试")


__all__ = [
    "CLEANUP_HOUR",
    "CLEANUP_JOB_ID",
    "CLEANUP_MINUTE",
    "CLEANUP_SCHEDULE",
    "cleanup_job_handler",
    "daily_cleanup_loop",
    "run_ticket_cleanup",
    "seconds_until_next_run",
]
