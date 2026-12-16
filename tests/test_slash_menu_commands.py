"""带斜杠的菜单指令清单：每一条都指向一个已经注册的指令。"""

import logging
import unittest

import nonebot_plugin_xiuxian_2  # imported before NoneBot is initialised
import nonebot
from nonebot import get_driver, on_command
from nonebot.rule import TRIE_VALUE, TrieRule

from nonebot_plugin_xiuxian_2.adapters.nonebot.slash_commands import (
    SLASH_MENU_COMMANDS,
    register_slash_menu_commands,
)


class SlashMenuCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        nonebot.init(command_start=[""])
        self.assertEqual(set(get_driver().config.command_start), {""})

    def test_every_entry_is_a_slash_name_pointing_at_a_registered_command(self) -> None:
        for slash, target in SLASH_MENU_COMMANDS.items():
            with self.subTest(slash=slash):
                self.assertTrue(slash.startswith("/"), slash)
                self.assertEqual(slash, "/" + slash[1:].lstrip("/"))
                self.assertFalse(target.startswith("/"), target)
        self.assertEqual(
            set(SLASH_MENU_COMMANDS),
            {"/修仙", "/修仙帮助", "/菜单", "/修炼", "/突破", "/历练", "/宗门", "/宠物"},
        )

    def test_registered_entries_reach_their_command(self) -> None:
        matchers = [
            on_command(command, aliases={"菜单"} if command == "修仙帮助" else set(), block=True)
            for command in ("修仙帮助", "修炼", "突破", "我的宗门", "我的宠物")
        ]

        registered = register_slash_menu_commands(matchers)

        self.assertEqual(registered["/修炼"], "修炼")
        self.assertEqual(registered["/宗门"], "我的宗门")
        self.assertNotIn("/历练", registered)  # 历练帮助 is not registered in this test
        prefix = TrieRule.prefix

        def resolved(text: str):
            found = prefix.longest_prefix(text)
            return None if not found else found.value

        self.assertEqual(resolved("/修炼"), TRIE_VALUE("", ("修炼",)))
        self.assertEqual(resolved("/修仙帮助"), TRIE_VALUE("", ("修仙帮助",)))
        self.assertEqual(resolved("/菜单"), TRIE_VALUE("", ("菜单",)))
        self.assertEqual(resolved("/修仙"), TRIE_VALUE("", ("修仙帮助",)))
        self.assertIsNone(resolved("/不存在的指令"))

    def test_unknown_target_is_logged_and_skipped(self) -> None:
        with self.assertLogs("nonebot_plugin_xiuxian_2.adapters.nonebot.slash_commands", logging.WARNING) as logs:
            registered = register_slash_menu_commands([])
        self.assertNotIn("/历练", registered)
        self.assertTrue(any("/历练" in line and "历练帮助" in line for line in logs.output))


if __name__ == "__main__":
    unittest.main()
