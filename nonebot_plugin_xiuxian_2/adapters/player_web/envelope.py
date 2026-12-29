"""玩家端 JSON 信封：``{ok, data | error{code, message, error_id?}, request_id}``。

``message`` 只来自 ``core/player_reasons.REASONS`` 白名单，不渲染异常文本。
"""

from __future__ import annotations

from typing import Any

from flask import g, jsonify

from ...core.player_reasons import REASONS
from ...features.player_web.reasons import PLAYER_WEB_DATA_UNAVAILABLE


def reason_message(code: str) -> str:
    return REASONS.get(code) or REASONS[PLAYER_WEB_DATA_UNAVAILABLE]


def current_request_id() -> str:
    return str(getattr(g, "player_web_request_id", "") or "")


def ok_response(data: Any, status: int = 200):
    return jsonify({"ok": True, "data": data, "request_id": current_request_id()}), status


def error_response(code: str, status: int, *, error_id: str | None = None, headers: dict[str, str] | None = None):
    error: dict[str, Any] = {"code": code, "message": reason_message(code)}
    if error_id:
        error["error_id"] = error_id
    g.player_web_reason = code
    response = jsonify({"ok": False, "error": error, "request_id": current_request_id()})
    response.status_code = status
    for name, value in (headers or {}).items():
        response.headers[name] = value
    return response


__all__ = ["current_request_id", "error_response", "ok_response", "reason_message"]
