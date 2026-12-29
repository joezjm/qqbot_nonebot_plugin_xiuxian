"""QQ 指令 `网页`：仅私聊签发、链接按钮 / 纯文本退化、各拒绝原因；群聊不读角色、不写票据、不含链接。"""

from __future__ import annotations

import nonebot

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init()

import re
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from nonebot.exception import FinishedException

from nonebot_plugin_xiuxian_2.adapters.player_web import runtime
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS
from nonebot_plugin_xiuxian_2.features.player_web.application import PlayerWebApplication
from nonebot_plugin_xiuxian_2.features.player_web.commands import format_ttl, link_reply_text
from nonebot_plugin_xiuxian_2.features.player_web.presentation import link_delivery
from nonebot_plugin_xiuxian_2.features.player_web.presentation import player_web_commands as commands
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings
from tests.test_player_web_tickets import BASE_URL, Clock, FakeRepository

LINK = re.compile(r"https?://|/v/")
URL = re.compile(re.escape(BASE_URL) + r"/v/[A-Za-z0-9_-]{43}")


class FakeDelivery:
    def __init__(self, *, keyboard: bool = True) -> None:
        self.enhanced: list[dict] = []
        self.plain: list[str] = []
        self._capabilities = SimpleNamespace(get=lambda bot: SimpleNamespace(markdown=True, keyboard=keyboard))

    async def reply_enhanced(self, bot, event, **kwargs):
        self.enhanced.append(kwargs)

    async def reply(self, bot, event, message, **kwargs):
        self.plain.append(str(message))


class Config:
    def __init__(self, **values) -> None:
        self.markdown_status = values.get("markdown_status", True)
        self.markdown_button_status = values.get("markdown_button_status", True)
        self.button_id2 = values.get("button_id2", "")


class _Case(unittest.IsolatedAsyncioTestCase):
    scene = "private"
    qq_bot = True
    keyboard = True
    impersonating: str | None = None

    def setUp(self) -> None:
        self.repository = FakeRepository(characters=("u1", "avatar-2"))
        self.clock = Clock()
        self.settings_config: dict = {"player_web_enabled": True}
        self.public_url = BASE_URL
        self.sent: list[tuple[str, dict]] = []
        self.delivery = FakeDelivery(keyboard=self.keyboard)
        self.check_user = Mock(return_value=(True, {"user_id": "u1"}, ""))
        self.event = SimpleNamespace(get_user_id=lambda: "qq-1")
        self.bot = object()

    def application(self) -> PlayerWebApplication:
        settings = load_player_web_settings(
            self.settings_config, public_base_url=self.public_url, pool_size=8, admin_web_port=5888
        )
        return PlayerWebApplication(settings, repository=self.repository, clock=self.clock)

    async def run_command(self, application=None):
        application = application or self.application()

        async def assign_bot(bot=None, event=None):
            return bot, None

        async def handle_send(bot, event, msg, **kwargs):
            self.sent.append((msg, kwargs))

        with (
            patch.object(commands, "assign_bot", assign_bot),
            patch.object(commands, "handle_send", handle_send),
            patch.object(commands, "check_user", self.check_user),
            patch.object(commands, "get_impersonating_target", Mock(return_value=self.impersonating)),
            patch.object(runtime, "application", Mock(return_value=application)),
            patch.object(link_delivery, "is_group_event", Mock(return_value=self.scene == "group")),
            patch.object(link_delivery, "get_chat_scene", Mock(return_value=self.scene)),
            patch.object(link_delivery, "is_qq_bot", Mock(return_value=self.qq_bot)),
            patch.object(link_delivery, "XiuConfig", Config),
            patch.object(link_delivery, "delivery_service", self.delivery),
        ):
            with self.assertRaises(FinishedException):
                await commands.web_entry_(self.bot, self.event)
        return application

    def all_text(self) -> str:
        parts = [msg for msg, _ in self.sent] + self.delivery.plain
        for item in self.delivery.enhanced:
            parts.append(item["markdown"])
            parts.append(item["fallback_text"])
            parts.extend(f"{label} {url}" for row in item["keyboard_rows"] for label, url in row)
        return "\n".join(str(part) for part in parts)


class PrivateIssueTests(_Case):
    async def test_private_chat_gets_link_button_and_one_ticket(self) -> None:
        await self.run_command()
        self.assertEqual(self.sent, [])
        [message] = self.delivery.enhanced
        self.assertEqual(message["markdown"], link_reply_text(86400))
        self.assertIn("24 小时内有效", message["markdown"])
        self.assertNotRegex(message["markdown"], LINK)
        [[(label, url)]] = message["keyboard_rows"]
        self.assertEqual(label, "打开修仙网页版")
        self.assertRegex(url, "^" + URL.pattern + "$")
        self.assertIn(url, message["fallback_text"])
        self.assertEqual(self.repository.inserts, 1)
        self.assertEqual(next(iter(self.repository.rows.values())).user_id, "u1")

    async def test_each_command_issues_a_new_link(self) -> None:
        application = await self.run_command()
        await self.run_command(application)
        urls = [item["keyboard_rows"][0][0][1] for item in self.delivery.enhanced]
        self.assertEqual(len(set(urls)), 2)
        self.assertEqual(self.repository.inserts, 2)

    async def test_avatar_uses_the_effective_user_id(self) -> None:
        self.check_user.return_value = (True, {"user_id": "avatar-2"}, "")
        await self.run_command()
        self.assertEqual(next(iter(self.repository.rows.values())).user_id, "avatar-2")

    async def test_ttl_text_follows_configuration(self) -> None:
        self.settings_config["player_web_view_ticket_ttl"] = 1800
        await self.run_command()
        self.assertIn("30 分钟内有效", self.delivery.enhanced[0]["markdown"])
        self.assertEqual((format_ttl(86400), format_ttl(300), format_ttl(301)), ("24 小时", "5 分钟", "301 秒"))

    async def test_missing_character_uses_existing_prompt(self) -> None:
        self.check_user.return_value = (False, None, "修仙界没有道友的信息，请输入【我要修仙】加入！")
        await self.run_command()
        self.assertEqual(self.sent, [("修仙界没有道友的信息，请输入【我要修仙】加入！", {"md_type": "我要修仙"})])
        self.assertEqual(self.repository.inserts, 0)

    async def test_issue_failure_has_locator_and_no_link(self) -> None:
        application = self.application()
        application.issue_view_ticket = Mock(side_effect=RuntimeError("db down"))
        with patch.object(commands.logger, "exception") as log:
            await self.run_command(application)
        [(text, _)] = self.sent
        self.assertRegex(text, r"^数据暂时无法加载，请稍后刷新。（定位号 [0-9a-f]{12}）$")
        self.assertNotIn("db down", text)
        log.assert_called_once()


class PlainFallbackTests(_Case):
    keyboard = False

    async def test_without_keyboard_private_chat_gets_plain_link(self) -> None:
        await self.run_command()
        self.assertEqual(self.delivery.enhanced, [])
        [text] = self.delivery.plain
        self.assertTrue(text.startswith(link_reply_text(86400)))
        self.assertRegex(text, URL)

    async def test_markdown_off_also_falls_back(self) -> None:
        with patch.object(link_delivery, "XiuConfig", lambda: Config(markdown_status=False)):
            self.assertFalse(link_delivery.link_buttons_enabled(self.bot))


class RejectionTests(_Case):
    async def assert_rejected(self, reason: str) -> None:
        await self.run_command()
        self.assertEqual([msg for msg, _ in self.sent], [REASONS[reason]])
        self.assertEqual(self.delivery.enhanced + self.delivery.plain, [])
        self.assertEqual(self.repository.inserts, 0)
        self.assertNotRegex(self.all_text(), LINK)

    async def test_disabled(self) -> None:
        self.settings_config["player_web_enabled"] = False
        await self.assert_rejected("player_web_disabled")
        self.check_user.assert_not_called()

    async def test_not_configured(self) -> None:
        self.public_url = ""
        await self.assert_rejected("player_web_not_configured")

    async def test_invalid_public_url(self) -> None:
        self.public_url = "https://127.0.0.1"
        await self.assert_rejected("player_web_not_configured")

    async def test_config_invalid(self) -> None:
        self.settings_config["player_web_max_concurrent_reads"] = 9
        await self.assert_rejected("player_web_config_invalid")

    async def test_impersonating(self) -> None:
        self.impersonating = "u1"
        await self.assert_rejected("player_web_impersonating")
        self.check_user.assert_not_called()


class GroupChatTests(_Case):
    scene = "group"

    async def test_group_chat_only_points_to_private_chat(self) -> None:
        await self.run_command()
        self.assertEqual([msg for msg, _ in self.sent], [REASONS["player_web_private_only"]])
        self.assertEqual(self.sent[0][1], {})
        self.check_user.assert_not_called()
        self.assertEqual(self.repository.inserts, 0)
        self.assertEqual(self.delivery.enhanced + self.delivery.plain, [])
        self.assertNotRegex(self.all_text(), LINK)


class ChannelChatTests(_Case):
    scene = "channel_private"

    async def test_channel_private_is_not_a_private_chat(self) -> None:
        await self.run_command()
        self.assertEqual([msg for msg, _ in self.sent], [REASONS["player_web_private_only"]])
        self.assertEqual(self.repository.inserts, 0)


class RegistrationTests(unittest.TestCase):
    def test_command_is_registered_with_ten_second_cooldown(self) -> None:
        import ast
        from pathlib import Path

        source = Path(commands.__file__).read_text(encoding="utf-8")
        self.assertIn('on_command(WEB_ENTRY_COMMAND, priority=10, block=True)', source)
        self.assertIn("@web_entry.handle(parameterless=[Cooldown(cd_time=10)])", source)
        ast.parse(source)
        self.assertEqual(commands.WEB_ENTRY_COMMAND, "网页")

    def test_command_name_does_not_collide_with_registered_commands(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_registry

        owners = [
            feature.key
            for feature in build_registry().features
            for command in feature.commands
            if "网页" in (command.name, *command.aliases)
        ]
        self.assertEqual(owners, ["player_web"])

    def test_entrypoint_identity(self) -> None:
        from nonebot_plugin_xiuxian_2.bootstrap.entrypoints import command_feature_identity

        self.assertEqual(command_feature_identity(commands.__name__), "xiuxian_player_web")


if __name__ == "__main__":
    unittest.main()
