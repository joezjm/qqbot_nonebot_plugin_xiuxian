from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot

nonebot.init()


def test_fusion_receipt_failure_reason_reaches_onebot_and_qq_adapters():
    from nonebot_plugin_xiuxian_2.core.errors import DomainError
    from nonebot_plugin_xiuxian_2.core.player_reasons import reason_text
    from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
    from tests.command_probe import make_event

    event = make_event("强行合成", "900001", 971001)
    onebot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: "OneBot V11"))
    qq = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: "QQ"))
    error = DomainError(
        "fusion_receipt_write_rejected",
        "fusion receipt write count mismatch",
        {"subject": "receipt"},
    )
    message = failure_reply("合成", error)
    for bot, markdown_enabled, fail_markdown in (
        (onebot, False, False),
        (qq, False, False),
        (qq, True, False),
        (qq, True, True),
    ):
        plain, markdown = AsyncMock(), AsyncMock()
        if fail_markdown:
            markdown.side_effect = RuntimeError("isolated fusion Markdown failure")
        config = SimpleNamespace(
            markdown_status=markdown_enabled,
            markdown_id="",
            markdown_id2="",
            markdown_button_status=False,
            message_optimization=False,
            img=False,
            at_sender=False,
            reference_reply=False,
        )
        with (
            patch.object(utils, "XiuConfig", return_value=config),
            patch.object(utils, "_allow_native_markdown", return_value=True),
            patch.object(utils, "handle_send2", plain),
            patch.object(utils, "handle_send_markdown", markdown),
        ):
            asyncio.run(utils.handle_send(bot, event, message))
        delivered = markdown if markdown_enabled and not fail_markdown else plain
        delivered.assert_awaited_once()
        rendered = str(delivered.await_args.args[2]).replace("\r", "")
        assert "操作回执" in rendered, rendered
        assert reason_text("fusion_receipt_write_rejected") in rendered, rendered
