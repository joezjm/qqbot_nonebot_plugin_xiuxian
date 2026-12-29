"""帮助页按钮“修仙状态查看”（11.3）：仅私聊整页帮助、键盘最后一行、复用缓存；
不显示时帮助与改动前逐字一致；按钮异常不影响帮助；缓存内容不被污染。"""

from __future__ import annotations

import nonebot

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init()

import re
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from nonebot.exception import FinishedException

from nonebot_plugin_xiuxian_2.adapters.nonebot import event_bridge as adapter_compat
from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
from nonebot_plugin_xiuxian_2.adapters.player_web import runtime
from nonebot_plugin_xiuxian_2.features.base.presentation import base_commands as base
from nonebot_plugin_xiuxian_2.features.player_web.application import PlayerWebApplication
from nonebot_plugin_xiuxian_2.features.player_web.presentation import help_entry, link_delivery
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings
from nonebot_plugin_xiuxian_2.infrastructure.messaging import delivery as delivery_module
from tests.test_player_web_tickets import BASE_URL, Clock, FakeRepository

URL = re.compile(re.escape(BASE_URL) + r"/v/[A-Za-z0-9_-]{43}")
LINK = re.compile(r"https?://|/v/")
QUICK = [("存档", "我的修仙信息"), ("关系", "关系帮助"), ("背包", "背包帮助"), ("地图", "地图帮助")]


class XiuConfig:
    overrides: dict = {}

    def __init__(self, *args, **kwargs) -> None:
        values = {
            "markdown_status": True,
            "markdown_id": "",
            "markdown_id2": "",
            "markdown_button_status": True,
            "button_id2": "",
            "message_optimization": False,
            "at_sender": False,
            "img": False,
            **self.overrides,
        }
        for key, value in values.items():
            setattr(self, key, value)


def _payload_parts(message):
    segments = list(message) if hasattr(message, "__iter__") and not isinstance(message, str) else [message]
    markdown, rows, text = "", [], []
    for segment in segments:
        kind = getattr(segment, "type", "text")
        if kind == "markdown":
            markdown = segment.data["markdown"].content
        elif kind == "keyboard":
            keyboard = segment.data["keyboard"]
            if keyboard.content is None:
                rows = [[("template", keyboard.id, None)]]
                continue
            rows = [
                [(button.render_data.label, button.action.data, button.action.type) for button in row.buttons]
                for row in keyboard.content.rows
            ]
        else:
            text.append(str(segment))
    return markdown, rows, "".join(text)


class _Case(unittest.IsolatedAsyncioTestCase):
    scene = "private"

    def setUp(self) -> None:
        XiuConfig.overrides = {}
        self.repository = FakeRepository(characters=("u1",))
        self.clock = Clock()
        self.settings_config = {"player_web_enabled": True}
        self.public_url = BASE_URL
        self.impersonating = None
        self.user_id = "u1"
        self.app = self.make_application()

    def make_application(self) -> PlayerWebApplication:
        settings = load_player_web_settings(
            self.settings_config, public_base_url=self.public_url, pool_size=8, admin_web_port=5888
        )
        return PlayerWebApplication(settings, repository=self.repository, clock=self.clock)

    async def send_help(self, *, keyword: str = "", qq_bot: bool = True, row_builder=None):
        sent = []
        bot = SimpleNamespace(self_id="10000", adapter=SimpleNamespace(get_name=lambda: "QQ" if qq_bot else "OneBot V11"))
        event = SimpleNamespace(
            scene=self.scene,
            group_id="900100",
            user_id="qq-1",
            message_id="help-test",
            get_user_id=lambda: "qq-1",
            sender=SimpleNamespace(card="", nickname=""),
        )

        async def capture(_bot, *, message, **kwargs):
            sent.append(message)
            return {"message_id": "captured"}

        async def assign_bot(bot=None, event=None):
            return bot, None

        args = SimpleNamespace(extract_plain_text=lambda: keyword)
        builder = row_builder or help_entry.build_help_web_row
        patches = [
            patch.object(utils, "XiuConfig", XiuConfig),
            patch.object(base, "XiuConfig", XiuConfig),
            patch.object(help_entry, "XiuConfig", XiuConfig),
            patch.object(link_delivery, "XiuConfig", XiuConfig),
            patch.object(utils, "get_chat_scene", return_value=self.scene),
            patch.object(utils, "is_group_event", return_value=self.scene == "group"),
            patch.object(utils, "get_real_id_async", AsyncMock(return_value="")),
            patch.object(delivery_module, "get_chat_scene", return_value=self.scene),
            patch.object(delivery_module, "get_group_id", return_value="900100"),
            patch.object(delivery_module, "get_user_id", return_value="qq-1"),
            patch.object(delivery_module, "is_qq_bot", return_value=qq_bot),
            patch.object(delivery_module, "send_group_message", capture),
            patch.object(delivery_module, "send_private_message", capture),
            patch.object(adapter_compat.CompatMessageSegment, "_is_qq_bot", new=staticmethod(lambda _bot: qq_bot)),
            patch.object(link_delivery, "is_group_event", Mock(return_value=self.scene == "group")),
            patch.object(link_delivery, "get_chat_scene", Mock(return_value=self.scene)),
            patch.object(link_delivery, "is_qq_bot", Mock(return_value=qq_bot)),
            patch.object(help_entry, "get_impersonating_target", Mock(return_value=self.impersonating)),
            patch.object(help_entry, "effective_user_id", Mock(side_effect=lambda _uid: self.user_id)),
            patch.object(runtime, "application", Mock(return_value=self.app)),
            patch.object(base, "assign_bot", assign_bot),
            patch("nonebot_plugin_xiuxian_2.features.player_web.presentation.help_entry.build_help_web_row", builder),
        ]
        for item in patches:
            item.start()
        try:
            with self.assertRaises(FinishedException):
                await base.help_in_(bot, event, args)
        finally:
            for item in reversed(patches):
                item.stop()
        self.assertEqual(len(sent), 1, sent)
        return _payload_parts(sent[0])

    async def baseline(self, **kwargs):
        """改动前的输出：不生成按钮时 send_help_message 的结果。"""

        async def no_row(bot, event):
            return None

        return await self.send_help(row_builder=no_row, **kwargs)


class PrivateHelpTests(_Case):
    async def test_private_help_appends_a_single_last_row(self) -> None:
        baseline_markdown, baseline_rows, _ = await self.baseline()
        markdown, rows, _ = await self.send_help()
        self.assertEqual(markdown, baseline_markdown)
        self.assertNotRegex(markdown, LINK)
        self.assertEqual(rows[:-1], baseline_rows)
        [(label, url, action_type)] = rows[-1]
        self.assertEqual(label, "修仙状态查看")
        self.assertRegex(url, "^" + URL.pattern + "$")
        self.assertEqual(action_type, 0)
        self.assertEqual(self.repository.inserts, 1)

    async def test_repeated_help_reuses_the_link_until_an_hour_remains(self) -> None:
        _, first, _ = await self.send_help()
        _, second, _ = await self.send_help()
        self.assertEqual(first[-1], second[-1])
        self.assertEqual(self.repository.inserts, 1)
        self.clock.now += 86400 - 3599
        _, third, _ = await self.send_help()
        self.assertNotEqual(first[-1], third[-1])
        self.assertEqual(self.repository.inserts, 2)

    async def test_keyword_search_is_unchanged(self) -> None:
        with (
            patch.object(base, "search_help_commands", Mock(return_value={})),
            patch.object(base, "format_help_search", Mock(return_value="检索结果")),
        ):
            _, rows, _ = await self.send_help(keyword="背包")
        self.assertNotRegex(str(rows), LINK)
        self.assertEqual(self.repository.inserts, 0)

    async def test_builder_failure_logs_locator_and_still_sends_help(self) -> None:
        baseline = await self.baseline()

        async def broken(bot, event):
            raise RuntimeError("boom")

        with patch.object(base.logger, "exception") as log:
            result = await self.send_help(row_builder=broken)
        self.assertEqual(result, baseline)
        [call] = log.call_args_list
        self.assertRegex(call.args[0], r"定位号=[0-9a-f]{12}")

    async def test_cached_payload_is_not_polluted(self) -> None:
        await self.baseline()
        before = utils._cached_help_message_payload(
            str(base.__base_help__), tuple(QUICK), False
        )
        snapshot = [list(row) for row in before[2]]
        await self.send_help()
        await self.send_help()
        after = utils._cached_help_message_payload(str(base.__base_help__), tuple(QUICK), False)
        self.assertIs(before, after)
        self.assertEqual([list(row) for row in after[2]], snapshot)
        self.assertNotRegex(str(after), LINK)


class HiddenButtonTests(_Case):
    async def assert_unchanged(self, **kwargs) -> None:
        baseline = await self.baseline(**kwargs)
        result = await self.send_help(**kwargs)
        self.assertEqual(result, baseline)
        self.assertNotRegex(str(result), LINK)
        self.assertEqual(self.repository.inserts, 0)

    async def test_disabled(self) -> None:
        self.settings_config["player_web_enabled"] = False
        self.app = self.make_application()
        await self.assert_unchanged()

    async def test_public_url_missing(self) -> None:
        self.public_url = ""
        self.app = self.make_application()
        await self.assert_unchanged()

    async def test_character_missing(self) -> None:
        self.user_id = "ghost"
        await self.assert_unchanged()

    async def test_impersonating(self) -> None:
        self.impersonating = "u1"
        await self.assert_unchanged()

    async def test_buttons_disabled(self) -> None:
        XiuConfig.overrides = {"markdown_button_status": False}
        await self.assert_unchanged()

    async def test_markdown_disabled(self) -> None:
        XiuConfig.overrides = {"markdown_status": False}
        await self.assert_unchanged()

    async def test_template_button_configured(self) -> None:
        XiuConfig.overrides = {"button_id2": "tpl-1"}
        await self.assert_unchanged()

    async def test_not_a_qq_official_bot(self) -> None:
        await self.assert_unchanged(qq_bot=False)


class GroupHelpTests(_Case):
    scene = "group"

    async def test_group_help_has_no_link_and_no_ticket(self) -> None:
        baseline = await self.baseline()
        result = await self.send_help()
        self.assertEqual(result, baseline)
        self.assertNotRegex(str(result), LINK)
        self.assertEqual(self.repository.inserts, 0)
        self.assertEqual(self.repository.finds, 0)


class SendHelpMessageTests(unittest.IsolatedAsyncioTestCase):
    async def test_extra_rows_are_ignored_when_rows_are_off(self) -> None:
        captured = {}

        async def handle_send(bot, event, msg, **kwargs):
            captured.update(kwargs)

        XiuConfig.overrides = {"markdown_button_status": False}
        with patch.object(utils, "XiuConfig", XiuConfig), patch.object(utils, "handle_send", handle_send):
            await utils.send_help_message(None, None, "帮助", k1="存档", v1="我的修仙信息", extra_rows=[[("x", "https://a.b")]])
        XiuConfig.overrides = {}
        self.assertIsNone(captured["keyboard_rows"])

    async def test_none_extra_rows_keeps_rows_identical(self) -> None:
        calls = []

        async def handle_send(bot, event, msg, **kwargs):
            calls.append((msg, kwargs))

        with patch.object(utils, "XiuConfig", XiuConfig), patch.object(utils, "handle_send", handle_send):
            await utils.send_help_message(None, None, "帮助", k1="存档", v1="我的修仙信息")
            await utils.send_help_message(None, None, "帮助", k1="存档", v1="我的修仙信息", extra_rows=None)
        self.assertEqual(calls[0], calls[1])


if __name__ == "__main__":
    unittest.main()
