"""网页链接只发在私聊：场景判定、键盘能力判定与链接按钮发送（11.2）。"""

from __future__ import annotations

from typing import Any

from ....adapters.nonebot.event_bridge import get_chat_scene, is_group_event
from ....adapters.nonebot.message_sender import is_qq_bot
from ....infrastructure.config.main import XiuConfig
from ....infrastructure.messaging.delivery import delivery_service


def is_private_chat(event: Any) -> bool:
    """只有普通私聊算私聊；群聊、频道（含频道私信）都不签发、不出现链接。"""
    return not is_group_event(event) and get_chat_scene(event) == "private"


def keyboard_capable(bot: Any) -> bool:
    registry = getattr(delivery_service, "_capabilities", None)
    try:
        capabilities = registry.get(bot) if registry is not None else None
    except Exception:  # noqa: BLE001 - 能力配置异常按“不支持键盘”处理
        return False
    return bool(capabilities is None or (capabilities.markdown and capabilities.keyboard))


def link_buttons_enabled(bot: Any) -> bool:
    """能否发出 Markdown + 链接按钮：QQ 官方机器人、开启 Markdown 与按钮、机器人支持键盘。"""
    config = XiuConfig()
    return bool(
        is_qq_bot(bot)
        and getattr(config, "markdown_status", False)
        and getattr(config, "markdown_button_status", False)
        and keyboard_capable(bot)
    )


async def send_link(bot: Any, event: Any, *, text: str, plain_text: str, label: str, url: str) -> None:
    """私聊发送链接按钮；不能显示按钮时退回纯文本链接（私聊只有本人可见）。"""
    if link_buttons_enabled(bot):
        await delivery_service.reply_enhanced(
            bot,
            event,
            markdown=text,
            fallback_text=plain_text,
            keyboard_rows=[[(label, url)]],
        )
        return
    await delivery_service.reply(bot, event, plain_text, include_reference=False)


__all__ = ["is_private_chat", "keyboard_capable", "link_buttons_enabled", "send_link"]
