"""Actual late matcher registration and framework dispatch, with isolated storage."""

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import tests
from nonebot_plugin_xiuxian_2.features.void_realm.repository import VoidRealmRepository
from nonebot_plugin_xiuxian_2.paths import get_paths


class ActiveCommandControlTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import nonebot
        try:
            driver = nonebot.get_driver()
        except ValueError:
            nonebot.init(command_start={""})
            driver = nonebot.get_driver()
        command_start = patch.object(driver.config, "command_start", {""})
        command_start.start()
        self.addCleanup(command_start.stop)
        # Other focused modules can load production preprocessors before this case.
        # The fixture explicitly permits its isolated group/private messages.
        events = sys.modules.get("nonebot_plugin_xiuxian_2.adapters.nonebot.events")
        if events is not None:
            for name, value in (("shield_private", False), ("response_group", False)):
                override = patch.object(events, name, value)
                override.start()
                self.addCleanup(override.stop)


    async def test_actual_alias_routes_qq_full_at_and_external_plugin_are_isolated(self):
        import nonebot
        nonebot.init(command_start={""})
        from nonebot.adapters.qq import Adapter, Bot, GroupMessageCreateEvent, GroupAtMessageCreateEvent
        from nonebot.adapters.qq.config import BotInfo
        from nonebot.adapters.qq.models import User
        from nonebot import on_command as native_on_command
        from nonebot_plugin_xiuxian_2.adapters.nonebot import matchers as routing
        from nonebot_plugin_xiuxian_2.adapters.nonebot.command_control import apply_disable_targets
        from nonebot_plugin_xiuxian_2.adapters.nonebot.commands import register_migrated_matchers
        from nonebot_plugin_xiuxian_2.features.admin.command_control_repository import AdminCommandControlRepository

        driver = nonebot.get_driver()
        first = register_migrated_matchers(driver, {"context": None})
        self.assertIs(first, register_migrated_matchers(driver, {}))
        # Use a unique test command; native registration belongs to another plugin.
        own = routing.on_command("控制夹具", aliases={"夹具别名"}, feature="base", priority=1, block=True)
        external = native_on_command("外部夹具", priority=1, block=True)
        calls = []

        @own.handle()
        async def own_handler():
            calls.append("own")

        @external.handle()
        async def external_handler():
            calls.append("external")

        routing.rebuild_on_compat_index()
        repository = AdminCommandControlRepository(get_paths().data / "command_disable.json")
        for name in ("今日运势", "修仙签到", "修仙补签", "送灵石", "我的赠送流水", "控制夹具"):
            self.assertIn(name, repository.known_commands())
        self.assertNotIn("外部夹具", repository.known_commands())
        self.assertEqual(repository.resolve_primary_name("签到"), "修仙签到")
        self.assertEqual(repository.resolve_primary_name("夹具别名"), "控制夹具")
        from nonebot.message import handle_event
        # Adapter network setup is unnecessary for dispatch; use its actual type
        # and methods without registering HTTP/WebSocket transports.
        adapter = Adapter.__new__(Adapter)
        adapter.driver = driver
        bot = Bot(adapter, "fixture-qq", BotInfo(id="fixture-qq", token="fixture", secret="fixture"))
        bot._self_info = User(id="fixture-qq", bot=True)
        sequence = 0

        async def dispatch(event_type, text):
            nonlocal sequence
            sequence += 1
            event = event_type(id="fixture-" + str(sequence), content=text, author={"id": "user", "member_openid": "user"},
                               group_id="group", group_openid="group")
            with patch.object(routing, "prime_user_blackhouse_status", return_value=False):
                await handle_event(bot, event)

        for event_type in (GroupMessageCreateEvent, GroupAtMessageCreateEvent):
            calls.clear()
            self.assertEqual(apply_disable_targets("夹具别名", disabled=True), (["控制夹具"], []))
            await dispatch(event_type, "控制夹具 参数")
            await dispatch(event_type, "夹具别名 参数")
            self.assertEqual(calls, [])
            await dispatch(event_type, "外部夹具")
            self.assertEqual(calls, ["external"])
            self.assertEqual(apply_disable_targets("控制夹具", disabled=False), (["控制夹具"], []))
            await dispatch(event_type, "夹具别名 参数")
            self.assertEqual(calls, ["external", "own"])
        own.destroy()
        external.destroy()
        routing.rebuild_on_compat_index()
        self.assertNotIn("控制夹具", repository.known_commands())


if __name__ == "__main__":
    unittest.main()
