"""帮助页按钮“修仙状态查看”（11.3）：仅私聊、整页帮助的键盘最末一行。

按开销从小到大判断，任一不满足返回 ``None``（不签发、不写库），帮助照常发出：
私聊且能发链接按钮 → 未配置模板按钮 ``button_id2`` → 玩家端可签发 → 不在伪装中 → 角色存在。
签发走复用缓存（``reuse=True``），同一玩家在有效期内多次帮助得到同一链接。
"""

from __future__ import annotations

import asyncio
from typing import Any

from ....adapters.nonebot.player_checks import effective_user_id
from ....adapters.player_web import runtime
from ....infrastructure.config.main import XiuConfig
from ...admin.impersonation_state import get_impersonating_target
from ..commands import HELP_BUTTON_LABEL, HELP_LANDING
from .link_delivery import is_private_chat, link_buttons_enabled


async def build_help_web_row(bot: Any, event: Any) -> list[tuple[str, str]] | None:
    if not is_private_chat(event) or not link_buttons_enabled(bot):
        return None
    if str(getattr(XiuConfig(), "button_id2", "") or "").strip():
        return None
    application = runtime.application()
    if application.settings.issue_rejection() is not None:
        return None
    original_user_id = str(event.get_user_id())
    if get_impersonating_target(original_user_id) is not None:
        return None
    user_id = effective_user_id(original_user_id)
    result = await asyncio.to_thread(application.issue_view_ticket, user_id, HELP_LANDING, reuse=True)
    if not result.ok:
        return None
    return [(HELP_BUTTON_LABEL, result.url)]


__all__ = ["build_help_web_row"]
