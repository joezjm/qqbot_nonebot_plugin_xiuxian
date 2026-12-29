"""``create_player_app``：玩家端只读 Flask 应用。

- 只读守卫：``before_request`` 中凡非 GET / HEAD 一律 405 + ``player_web_read_only``（含 OPTIONS，
  不开 CORS），在路由分发之前执行，不论路径是否存在。
- 安全头：CSP、``X-Frame-Options: DENY``、``Referrer-Policy: no-referrer``、``no-store`` 等。
- 限频：``/v/`` 每 IP 每分钟 30 次、``/api/p1/`` 120 次，超限 429。
- 读并发：数据接口经 :func:`read_slot` 进入同一个闸门，2 秒内排不到返回 503 + ``player_web_busy``。
- 日志：访问日志前缀 ``[玩家网页]``，路径中的票据脱敏为 ``/v/***``；未知异常带定位号。
- 不使用 Flask session；``secret_key`` 为进程内随机值，仅为满足 Flask 要求。
"""

from __future__ import annotations

import hashlib
import secrets
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from flask import Flask, current_app, g, request, send_from_directory
from werkzeug.exceptions import HTTPException

from ...features.player_web.reasons import (
    PLAYER_WEB_BUSY,
    PLAYER_WEB_DATA_UNAVAILABLE,
    PLAYER_WEB_DISABLED,
    PLAYER_WEB_NOT_FOUND,
    PLAYER_WEB_RATE_LIMITED,
    PLAYER_WEB_READ_ONLY,
)
from ...features.player_web.settings import PlayerWebSettings
from .access import RateLimiter, ReadGate, ReadGateBusy, TrustedProxyMiddleware, redact_path
from .envelope import error_response, ok_response
from .pages import reject

STATIC_FOLDER = Path(__file__).resolve().parent / "static"

EXTENSION_KEY = "xiuxian_player_web"
SAFE_METHODS = frozenset({"GET", "HEAD"})
VIEW_RATE_LIMIT = 30
API_RATE_LIMIT = 120
RATE_WINDOW_SECONDS = 60.0
READ_GATE_TIMEOUT = 2.0
CONTENT_SECURITY_POLICY = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
}


def _default_log() -> Any:
    from nonebot.log import logger

    return logger


@dataclass
class PlayerWebAppState:
    settings: PlayerWebSettings
    read_gate: ReadGate
    rate_limits: tuple[tuple[str, str, RateLimiter], ...]
    log: Any
    clock: Callable[[], float] = field(default=time.monotonic)


def app_state() -> PlayerWebAppState:
    return current_app.extensions[EXTENSION_KEY]


def read_slot():
    """数据接口在 ``with read_slot():`` 内读取；排不到时抛 ``ReadGateBusy``（统一转为 503）。"""
    return app_state().read_gate.slot()


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


_STATIC_HASHES: dict[tuple[str, int], str] = {}


def static_url(filename: str) -> str:
    """``/static/<filename>?v=<内容哈希>``：内容变化即换 URL，静态资源可放心缓存。"""
    path = (STATIC_FOLDER / filename).resolve()
    if STATIC_FOLDER not in path.parents or not path.is_file():
        return f"/static/{filename}"
    key = (str(path), path.stat().st_mtime_ns)
    digest = _STATIC_HASHES.get(key)
    if digest is None:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:10]
        _STATIC_HASHES[key] = digest
    return f"/static/{filename}?v={digest}"


def create_player_app(
    settings: PlayerWebSettings,
    *,
    log: Any = None,
    clock: Callable[[], float] = time.monotonic,
    read_gate_timeout: float = READ_GATE_TIMEOUT,
    register_routes: Iterable[Callable[[Flask], None]] = (),
) -> Flask:
    app = Flask(__name__, static_folder=None, template_folder="templates")
    app.secret_key = secrets.token_bytes(32)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    app.config["PROVIDE_AUTOMATIC_OPTIONS"] = False
    app.json.ensure_ascii = False
    app.jinja_env.globals["static_url"] = static_url
    state = PlayerWebAppState(
        settings=settings,
        read_gate=ReadGate(settings.max_concurrent_reads, timeout=read_gate_timeout),
        rate_limits=(
            ("/v/", "view", RateLimiter(VIEW_RATE_LIMIT, RATE_WINDOW_SECONDS, clock=clock)),
            ("/api/p1/", "api", RateLimiter(API_RATE_LIMIT, RATE_WINDOW_SECONDS, clock=clock)),
        ),
        log=log if log is not None else _default_log(),
        clock=clock,
    )
    app.extensions[EXTENSION_KEY] = state
    app.wsgi_app = TrustedProxyMiddleware(app.wsgi_app, settings.trusted_proxies)

    @app.before_request
    def enforce_read_only_and_limits():
        g.player_web_request_id = uuid.uuid4().hex[:16]
        g.player_web_started = state.clock()
        if request.method not in SAFE_METHODS:
            state.log.warning(
                f"[玩家网页] 只读拒绝：{request.method} {redact_path(request.path)} "
                f"ip={request.remote_addr} rid={g.player_web_request_id}"
            )
            return error_response(PLAYER_WEB_READ_ONLY, 405, headers={"Allow": "GET, HEAD"})
        if not settings.enabled:
            return reject(PLAYER_WEB_DISABLED, 404)
        for prefix, bucket, limiter in state.rate_limits:
            if request.path.startswith(prefix):
                allowed, retry_after = limiter.hit(f"{bucket}:{request.remote_addr}")
                if not allowed:
                    return reject(PLAYER_WEB_RATE_LIMITED, 429, headers={"Retry-After": str(retry_after)})
                break
        return None

    @app.after_request
    def apply_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        request_id = str(getattr(g, "player_web_request_id", "") or "")
        response.headers["X-Request-ID"] = request_id
        started = getattr(g, "player_web_started", None)
        elapsed = int((state.clock() - started) * 1000) if started is not None else 0
        reason = str(getattr(g, "player_web_reason", "") or "")
        path = redact_path(request.full_path.rstrip("?"))
        state.log.info(
            f"[玩家网页] {request.method} {path} {response.status_code} {elapsed}ms "
            f"ip={request.remote_addr} rid={request_id}" + (f" reason={reason}" if reason else "")
        )
        return response

    @app.errorhandler(ReadGateBusy)
    def handle_busy(_exc):
        return reject(PLAYER_WEB_BUSY, 503, headers={"Retry-After": "2"})

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        if exc.code == 404:
            return reject(PLAYER_WEB_NOT_FOUND, 404)
        if exc.code == 405:
            return error_response(PLAYER_WEB_READ_ONLY, 405, headers={"Allow": "GET, HEAD"})
        error_id = _new_id()
        state.log.warning(
            f"[玩家网页] HTTP {exc.code}：{redact_path(request.path)} 定位号={error_id} "
            f"rid={getattr(g, 'player_web_request_id', '')}"
        )
        return reject(PLAYER_WEB_DATA_UNAVAILABLE, int(exc.code or 500), error_id=error_id)

    @app.errorhandler(Exception)
    def handle_unexpected(_exc: Exception):
        error_id = _new_id()
        state.log.exception(
            f"[玩家网页] 未知异常：{request.method} {redact_path(request.path)} 定位号={error_id} "
            f"rid={getattr(g, 'player_web_request_id', '')}"
        )
        return reject(PLAYER_WEB_DATA_UNAVAILABLE, 500, error_id=error_id)

    @app.get("/static/<path:filename>")
    def player_static(filename: str):
        return send_from_directory(STATIC_FOLDER, filename, max_age=3600)

    @app.get("/healthz")
    def healthz():
        return ok_response({"status": "ok"})

    for register in register_routes:
        register(app)
    return app


__all__ = [
    "API_RATE_LIMIT",
    "CONTENT_SECURITY_POLICY",
    "EXTENSION_KEY",
    "PlayerWebAppState",
    "SECURITY_HEADERS",
    "VIEW_RATE_LIMIT",
    "app_state",
    "create_player_app",
    "read_slot",
    "static_url",
]
