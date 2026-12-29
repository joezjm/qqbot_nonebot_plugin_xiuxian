"""玩家端只读接口 ``/api/p1/*``（技术方案 7.1、10）。

- 只注册 GET（Flask 自动附带 HEAD）；写方法由 app 的只读守卫统一 405。
- 每个请求都从 ``pw_view`` Cookie 重新解析票据：无效 / 过期 / 角色不存在 401，玩家端关闭 404；
  不做滑动续期。
- 票据解析与数据读取都在同一个 ``read_slot()`` 内（读并发上限，排不到 503 + ``player_web_busy``）。
- 未知异常交给 app 的统一处理：500 + 定位号 + ``player_web_data_unavailable``，不返回旧数据。
"""

from __future__ import annotations

from typing import Any, Callable

from flask import Flask, request

from ...features.player_web.application import PlayerWebApplication
from ...features.player_web.read_models import CharacterMissing, NotFound, PlayerWebReadModels
from ...features.player_web.reasons import PLAYER_WEB_CHARACTER_MISSING, PLAYER_WEB_NOT_FOUND
from ...features.player_web.schemas import ResolveResult
from .app import read_slot
from .envelope import error_response, ok_response
from .routes import VIEW_COOKIE

API_PREFIX = "/api/p1"
_TICKET_STATUS = {
    "player_web_ticket_invalid": 401,
    "player_web_ticket_expired": 401,
    "player_web_character_missing": 401,
    "player_web_disabled": 404,
}


def make_api_routes(
    application_provider: Callable[[], PlayerWebApplication],
    read_models: PlayerWebReadModels,
) -> Callable[[Flask], None]:
    """返回注册函数，供 ``create_player_app(register_routes=...)`` 使用。"""

    def run(reader: Callable[[ResolveResult], Any]):
        token = request.cookies.get(VIEW_COOKIE, "")
        with read_slot():
            ticket = application_provider().resolve_view_ticket(token)
            if not ticket.ok:
                return error_response(ticket.reason, _TICKET_STATUS.get(ticket.reason, 401))
            try:
                data = reader(ticket)
            except CharacterMissing:
                return error_response(PLAYER_WEB_CHARACTER_MISSING, 401)
            except NotFound:
                return error_response(PLAYER_WEB_NOT_FOUND, 404)
        return ok_response(data)

    def register(app: Flask) -> None:
        @app.get(f"{API_PREFIX}/me")
        def api_me():
            return run(lambda t: read_models.me(t.user_id, expires_in=t.expires_in))

        @app.get(f"{API_PREFIX}/overview")
        def api_overview():
            return run(lambda t: {**read_models.overview(t.user_id), "expires_in": t.expires_in})

        @app.get(f"{API_PREFIX}/daily")
        def api_daily():
            return run(lambda t: read_models.daily(t.user_id))

        @app.get(f"{API_PREFIX}/rank")
        def api_rank():
            board = request.args.get("board", "realm")
            return run(lambda t: read_models.rank(t.user_id, board))

        @app.get(f"{API_PREFIX}/training")
        def api_training():
            return run(lambda t: read_models.training(t.user_id))

        @app.get(f"{API_PREFIX}/breakthrough")
        def api_breakthrough():
            return run(lambda t: read_models.breakthrough(t.user_id))

        @app.get(f"{API_PREFIX}/backpack")
        def api_backpack():
            cat = request.args.get("cat", "all")
            query = request.args.get("q", "")
            page = request.args.get("page", "1")
            return run(lambda t: read_models.backpack(t.user_id, cat=cat, q=query, page=page))

        @app.get(f"{API_PREFIX}/items/<goods_id>")
        def api_item(goods_id: str):
            return run(lambda t: read_models.item(t.user_id, goods_id))

        @app.get(f"{API_PREFIX}/guides")
        def api_guides():
            return run(lambda _t: read_models.guides())

    return register


__all__ = ["API_PREFIX", "make_api_routes"]
