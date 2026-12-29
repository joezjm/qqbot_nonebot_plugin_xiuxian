"""QQ 指令 `网页` 与帮助页按钮的回复文本（不导入框架；NoneBot 入口在 ``presentation``）。"""

from __future__ import annotations

from ...core.player_reasons import REASONS
from .reasons import PLAYER_WEB_DATA_UNAVAILABLE

WEB_ENTRY_COMMAND = "网页"
WEB_ENTRY_BUTTON = "打开修仙网页版"
HELP_BUTTON_LABEL = "修仙状态查看"
HELP_LANDING = "home"
WEB_ENTRY_LANDING = "home"


def format_ttl(seconds: int) -> str:
    """有效期文案：整小时写“N 小时”，整分钟写“N 分钟”，否则写“N 秒”。"""
    seconds = max(0, int(seconds))
    if seconds and seconds % 3600 == 0:
        return f"{seconds // 3600} 小时"
    if seconds and seconds % 60 == 0:
        return f"{seconds // 60} 分钟"
    return f"{seconds} 秒"


def link_reply_text(ttl: int) -> str:
    return f"修仙网页版 · {format_ttl(ttl)}内有效（有效期内可重复打开），仅供本人查看，请勿转发"


def link_plain_text(ttl: int, url: str) -> str:
    """不能显示按钮时的纯文本回复（只在私聊发出）。"""
    return f"{link_reply_text(ttl)}\n{url}"


def rejection_text(reason: str) -> str:
    return REASONS.get(reason) or REASONS[PLAYER_WEB_DATA_UNAVAILABLE]


def failure_text(error_id: str) -> str:
    return f"{REASONS[PLAYER_WEB_DATA_UNAVAILABLE]}（定位号 {error_id}）"


__all__ = [
    "HELP_BUTTON_LABEL",
    "HELP_LANDING",
    "WEB_ENTRY_BUTTON",
    "WEB_ENTRY_COMMAND",
    "WEB_ENTRY_LANDING",
    "failure_text",
    "format_ttl",
    "link_plain_text",
    "link_reply_text",
    "rejection_text",
]
