"""玩家端 HTML 页面：失效页、“请在手机 QQ 中打开”页与 H5 外壳。

页面路径（非 ``/api/``、``/static/``、``/healthz`` 的 GET / HEAD 请求）出错时返回失效页，
接口路径返回 JSON 信封；文案都来自 ``core/player_reasons.REASONS`` 白名单。
"""

from __future__ import annotations

from typing import Any

from flask import g, render_template, request

from ...features.player_web.commands import WEB_ENTRY_COMMAND
from ...features.player_web.reasons import (
    PLAYER_WEB_BUSY,
    PLAYER_WEB_CHARACTER_MISSING,
    PLAYER_WEB_DATA_UNAVAILABLE,
    PLAYER_WEB_DISABLED,
    PLAYER_WEB_NOT_FOUND,
    PLAYER_WEB_NOT_IN_MOBILE_QQ,
    PLAYER_WEB_RATE_LIMITED,
    PLAYER_WEB_TICKET_EXPIRED,
    PLAYER_WEB_TICKET_INVALID,
)
from .envelope import error_response, reason_message

PAGE_TITLES = {
    PLAYER_WEB_TICKET_INVALID: "链接无效",
    PLAYER_WEB_TICKET_EXPIRED: "链接已过期",
    PLAYER_WEB_CHARACTER_MISSING: "角色不存在",
    PLAYER_WEB_DISABLED: "网页版暂未开放",
    PLAYER_WEB_NOT_FOUND: "页面不存在",
    PLAYER_WEB_RATE_LIMITED: "访问太频繁",
    PLAYER_WEB_BUSY: "查看的人较多",
    PLAYER_WEB_DATA_UNAVAILABLE: "暂时无法加载",
    PLAYER_WEB_NOT_IN_MOBILE_QQ: "请在手机 QQ 中打开",
}
CREATE_CHARACTER_COMMAND = "我要修仙"
_NON_PAGE_PREFIXES = ("/api/", "/static/")
_NON_PAGE_PATHS = frozenset({"/healthz"})


def wants_page() -> bool:
    path = request.path or "/"
    if request.method not in {"GET", "HEAD"}:
        return False
    return path not in _NON_PAGE_PATHS and not path.startswith(_NON_PAGE_PREFIXES)


def render_notice(code: str, status: int, *, error_id: str | None = None, headers: dict[str, str] | None = None):
    """失效页 / 引导页：标题、原因文案、可复制的指令；``error_id`` 为未知异常的定位号。"""
    g.player_web_reason = code
    command = CREATE_CHARACTER_COMMAND if code == PLAYER_WEB_CHARACTER_MISSING else WEB_ENTRY_COMMAND
    body = render_template(
        "notice.html",
        title=PAGE_TITLES.get(code, PAGE_TITLES[PLAYER_WEB_DATA_UNAVAILABLE]),
        message=reason_message(code),
        command=command,
        error_id=error_id or "",
        guide=code == PLAYER_WEB_NOT_IN_MOBILE_QQ,
    )
    headers = dict(headers or {})
    headers["Content-Type"] = "text/html; charset=utf-8"
    return body, status, headers


def reject(code: str, status: int, *, error_id: str | None = None, headers: dict[str, str] | None = None) -> Any:
    if wants_page():
        return render_notice(code, status, error_id=error_id, headers=headers)
    return error_response(code, status, error_id=error_id, headers=headers)


__all__ = ["PAGE_TITLES", "reject", "render_notice", "wants_page"]
