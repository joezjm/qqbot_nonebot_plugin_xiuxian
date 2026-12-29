"""QQ 指令 `网页`：仅私聊签发查阅票据并回复链接按钮（11.1）。

群聊只回复“去私聊”提示：不读角色、不写票据、消息中没有任何链接或按钮。
"""

from __future__ import annotations

import asyncio
import uuid

from nonebot.log import logger

from ....adapters.nonebot.cooldown import Cooldown, assign_bot
from ....adapters.nonebot.event_bridge import Bot, GroupMessageEvent, PrivateMessageEvent
from ....adapters.nonebot.matchers import on_command
from ....adapters.nonebot.message_helpers import handle_send
from ....adapters.nonebot.player_checks import check_user
from ....adapters.player_web import runtime
from ...admin.impersonation_state import get_impersonating_target
from ..commands import (
    WEB_ENTRY_BUTTON,
    WEB_ENTRY_COMMAND,
    WEB_ENTRY_LANDING,
    failure_text,
    link_plain_text,
    link_reply_text,
    rejection_text,
)
from ..reasons import PLAYER_WEB_CHARACTER_MISSING, PLAYER_WEB_IMPERSONATING, PLAYER_WEB_PRIVATE_ONLY
from .link_delivery import is_private_chat, send_link

web_entry = on_command(WEB_ENTRY_COMMAND, priority=10, block=True)


@web_entry.handle(parameterless=[Cooldown(cd_time=10)])
async def web_entry_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    bot, _send_group_id = await assign_bot(bot=bot, event=event)
    if not is_private_chat(event):
        await handle_send(bot, event, rejection_text(PLAYER_WEB_PRIVATE_ONLY))
        await web_entry.finish()
    application = runtime.application()
    if get_impersonating_target(str(event.get_user_id())) is not None:
        precheck = PLAYER_WEB_IMPERSONATING
    else:
        precheck = application.settings.issue_rejection()
    if precheck is not None:
        await handle_send(bot, event, rejection_text(precheck))
        await web_entry.finish()
    is_user, user_info, message = check_user(event)
    if not is_user:
        await handle_send(bot, event, message, md_type="我要修仙")
        await web_entry.finish()
    try:
        result = await asyncio.to_thread(
            application.issue_view_ticket, str(user_info["user_id"]), WEB_ENTRY_LANDING
        )
    except Exception:
        error_id = uuid.uuid4().hex[:12]
        logger.exception(f"[玩家网页] 签发票据失败 定位号={error_id}")
        await handle_send(bot, event, failure_text(error_id))
        await web_entry.finish()
    if not result.ok:
        reply = message if result.reason == PLAYER_WEB_CHARACTER_MISSING and message else rejection_text(result.reason)
        await handle_send(bot, event, reply)
        await web_entry.finish()
    ttl = application.settings.view_ticket_ttl
    await send_link(
        bot,
        event,
        text=link_reply_text(ttl),
        plain_text=link_plain_text(ttl, result.url),
        label=WEB_ENTRY_BUTTON,
        url=result.url,
    )
    await web_entry.finish()


__all__ = ["web_entry", "web_entry_"]
