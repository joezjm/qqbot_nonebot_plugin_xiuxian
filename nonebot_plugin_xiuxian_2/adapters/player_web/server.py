"""玩家端独立 Werkzeug server：启停挂到 ``bootstrap.legacy``，失败只记日志与状态，不影响机器人启动。"""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Callable

from nonebot.log import logger
from werkzeug.serving import BaseWSGIServer, WSGIRequestHandler, make_server

from ...bootstrap.legacy import register_legacy_shutdown, register_legacy_startup
from ...features.player_web.deploy_config import (
    STATE_CONFIG_INVALID,
    STATE_DISABLED,
    STATE_FAILED,
    STATE_RUNNING,
    STATE_STOPPED,
    RuntimeSnapshot,
)
from ...features.player_web.application import PlayerWebApplication
from ...features.player_web.jobs import daily_cleanup_loop, run_ticket_cleanup
from ...features.player_web.read_models import PlayerWebReadModels
from ...features.player_web.reasons import PLAYER_WEB_NOT_CONFIGURED
from . import runtime
from .access import redact_path
from .api_routes import make_api_routes
from .app import create_player_app
from .routes import make_entry_routes

THREAD_NAME = "xiuxian-player-web"

_lock = threading.Lock()
_server: BaseWSGIServer | None = None
_thread: threading.Thread | None = None
_cleanup_task: "asyncio.Task[None] | None" = None


class RedactingRequestHandler(WSGIRequestHandler):
    """访问日志由 app 统一记录（已脱敏）；Werkzeug 自身的错误日志也脱敏后转给 NoneBot 日志。"""

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        return None

    def log(self, type: str, message: str, *args: Any) -> None:
        try:
            text = message % args if args else message
        except (TypeError, ValueError):
            text = message
        line = f"[玩家网页] {self.address_string()} {redact_path(text)}"
        if type == "error":
            logger.warning(line)
        else:
            logger.debug(line)


def _listen_text(host: str, port: int) -> str:
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def start_player_web_server(
    snapshot: RuntimeSnapshot | None = None,
    *,
    server_factory: Callable[..., BaseWSGIServer] = make_server,
) -> bool:
    """按启动快照启动玩家端；未启用、配置不合法或监听失败时返回 ``False`` 并记录状态。"""
    global _server, _thread
    with _lock:
        if _server is not None:
            return True
        current = snapshot or runtime.snapshot()
        settings = current.settings
        listen = _listen_text(settings.host, settings.port)
        if not settings.enabled:
            runtime.set_server_status(STATE_DISABLED, listen=listen)
            logger.info("[玩家网页] 未启用（player_web_enabled=False），不监听端口")
            return False
        if settings.problems:
            reason = "；".join(f"{name}：{message}" for name, message in settings.problems)
            runtime.set_server_status(STATE_CONFIG_INVALID, reason=reason, listen=listen)
            logger.warning(f"[玩家网页] 运行配置不合法，未启动：{reason}")
            return False
        if settings.issue_rejection() == PLAYER_WEB_NOT_CONFIGURED:
            detail = settings.public_base_url_error or "未设置"
            logger.warning(
                f"[玩家网页] 公网访问地址{detail}（来源：{current.public_base_url_source}），"
                "玩家端照常监听，但不会发放网页链接"
            )
        if settings.dev_mode:
            logger.warning("[玩家网页] 本地调试模式已开启：链接可用 http / 本机地址并由浏览器直接打开，请勿用于生产环境")
        try:
            if snapshot is None:
                provider = runtime.application
            else:
                bound = PlayerWebApplication(settings)
                provider = lambda: bound  # noqa: E731 - 测试传入的快照用独立实例
            read_models = PlayerWebReadModels(log=logger)
            app = create_player_app(
                settings,
                register_routes=(
                    make_entry_routes(provider, dev_mode=settings.dev_mode, cookie_secure=settings.cookie_secure()),
                    make_api_routes(provider, read_models),
                ),
            )
            server = server_factory(
                settings.host, settings.port, app, threaded=True, request_handler=RedactingRequestHandler
            )
        except (OSError, SystemExit) as exc:
            detail = getattr(exc, "strerror", None) or str(exc) or type(exc).__name__
            reason = f"{listen} 无法监听：{detail}"
            runtime.set_server_status(STATE_FAILED, reason=reason, listen=listen)
            logger.error(f"[玩家网页] 启动失败：{reason}")
            return False
        thread = threading.Thread(target=server.serve_forever, name=THREAD_NAME, daemon=True)
        _server, _thread = server, thread
        thread.start()
        listen = _listen_text(settings.host, server.server_port)
        runtime.set_server_status(STATE_RUNNING, listen=listen)
        logger.info(f"[玩家网页] 已启动：{listen}")
        return True


def stop_player_web_server() -> None:
    global _server, _thread
    with _lock:
        server, thread = _server, _thread
        _server, _thread = None, None
    if server is None:
        return
    server.shutdown()
    server.server_close()
    if thread is not None and thread.is_alive():
        thread.join(timeout=5)
    runtime.set_server_status(STATE_STOPPED)
    logger.info("[玩家网页] 已停止")


def _cleanup_now() -> int:
    return run_ticket_cleanup(runtime.application())


def start_cleanup_task() -> None:
    """每日清理过期票据（不论玩家端是否启用：关闭后旧票据也要回收）。"""
    global _cleanup_task
    if _cleanup_task is None or _cleanup_task.done():
        _cleanup_task = asyncio.get_running_loop().create_task(
            daily_cleanup_loop(_cleanup_now), name="xiuxian-player-web-ticket-cleanup"
        )


async def stop_cleanup_task() -> None:
    global _cleanup_task
    task, _cleanup_task = _cleanup_task, None
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


@register_legacy_startup
async def start_player_web_server_on_startup() -> None:
    try:
        await asyncio.to_thread(start_player_web_server)
    except Exception as exc:
        runtime.set_server_status(STATE_FAILED, reason=f"{type(exc).__name__}")
        logger.exception(f"[玩家网页] 启动异常：{type(exc).__name__}")
    start_cleanup_task()


@register_legacy_shutdown
async def stop_player_web_server_on_shutdown() -> None:
    await stop_cleanup_task()
    await asyncio.to_thread(stop_player_web_server)


__all__ = [
    "RedactingRequestHandler",
    "start_cleanup_task",
    "stop_cleanup_task",
    "start_player_web_server",
    "stop_player_web_server",
]
