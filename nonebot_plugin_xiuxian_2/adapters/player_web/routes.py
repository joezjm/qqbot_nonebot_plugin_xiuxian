"""玩家端入口路由：``/v/<token>`` 与 ``/app``（只读，仅 GET / HEAD）。

- ``/v/<token>``：非手机 QQ 先显示引导页（不查票据；本地调试模式下不校验，浏览器可直接打开）；
  票据有效 → 设置 ``pw_view`` Cookie 并 302 到 ``/app#/<landing>``，URL 中不再带票据；
  无效 / 过期 / 角色不存在 → 失效页。
- ``/app``：每次都重新解析 Cookie，无效时显示失效页；有效时返回 H5 外壳。
- 环境识别只用于展示引导页，不是安全依据（安全依据是票据）。
"""

from __future__ import annotations

import re
from typing import Any, Callable

from flask import Flask, Response, g, redirect, render_template, request

from ...features.player_web.application import PlayerWebApplication, user_tag
from ...features.player_web.reasons import PLAYER_WEB_NOT_IN_MOBILE_QQ
from .app import app_state, read_slot
from .pages import render_notice

VIEW_COOKIE = "pw_view"
_QQ_UA = re.compile(r"\bQQ/\d", re.I)
_MOBILE_UA = re.compile(r"Mobile|Android|iPhone", re.I)
_WECHAT_UA = re.compile(r"MicroMessenger", re.I)
_STATUS = {
    "player_web_ticket_invalid": 401,
    "player_web_ticket_expired": 401,
    "player_web_character_missing": 401,
    "player_web_disabled": 404,
}


def is_mobile_qq(user_agent: str | None) -> bool:
    text = str(user_agent or "")
    return bool(_QQ_UA.search(text) and _MOBILE_UA.search(text) and not _WECHAT_UA.search(text))


def set_view_cookie(response: Response, token: str, max_age: int, *, secure: bool = True) -> None:
    response.set_cookie(
        VIEW_COOKIE,
        token,
        max_age=max(1, int(max_age)),
        path="/",
        secure=secure,
        httponly=True,
        samesite="Lax",
    )


def make_entry_routes(
    application_provider: Callable[[], PlayerWebApplication],
    *,
    dev_mode: bool = False,
    cookie_secure: bool = True,
) -> Callable[[Flask], None]:
    """返回注册函数，供 ``create_player_app(register_routes=...)`` 使用。

    ``dev_mode`` 为本地调试模式：不校验手机 QQ；``cookie_secure`` 决定查看 Cookie 是否带 ``Secure``。
    """

    def register(app: Flask) -> None:
        @app.get("/v/<token>")
        def view_entry(token: str) -> Any:
            if not dev_mode and not is_mobile_qq(request.headers.get("User-Agent")):
                return render_notice(PLAYER_WEB_NOT_IN_MOBILE_QQ, 200)
            with read_slot():
                result = application_provider().resolve_view_ticket(token)
            if not result.ok:
                app_state().log.info(
                    f"[玩家网页] 进入失败 reason={result.reason} rid={getattr(g, 'player_web_request_id', '')}"
                )
                return render_notice(result.reason, _STATUS.get(result.reason, 401))
            app_state().log.info(
                f"[玩家网页] 进入 user={user_tag(result.user_id)} landing={result.landing} "
                f"剩余={result.expires_in}s rid={getattr(g, 'player_web_request_id', '')}"
            )
            response = redirect(f"/app#/{result.landing}", code=302)
            set_view_cookie(response, token, result.expires_in, secure=cookie_secure)
            return response

        @app.get("/app")
        def app_shell() -> Any:
            token = request.cookies.get(VIEW_COOKIE, "")
            with read_slot():
                result = application_provider().resolve_view_ticket(token)
            if not result.ok:
                return render_notice(result.reason, _STATUS.get(result.reason, 401))
            return render_template("app.html", expires_in=result.expires_in, landing=result.landing)

    return register


__all__ = ["VIEW_COOKIE", "is_mobile_qq", "make_entry_routes", "set_view_cookie"]
