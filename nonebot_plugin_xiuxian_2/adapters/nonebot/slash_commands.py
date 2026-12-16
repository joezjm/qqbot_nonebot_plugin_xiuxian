"""带斜杠的菜单指令。

COMMAND_START 只配置了空前缀，所以 "/修炼" 本身是一个独立的指令名，不会进入 "修炼"。
这里把它们登记到一个清单里，启动时逐条指向同名的现有指令，处理逻辑、冷却和权限
都与不带斜杠的写法完全一致。

新增一个带斜杠的指令，只需在 SLASH_MENU_COMMANDS 里加一行：键是以 "/" 开头的写法，
值是一个已经注册的指令名或它的别名。
"""

from __future__ import annotations

import logging

from nonebot.rule import TRIE_VALUE, TrieRule

logger = logging.getLogger(__name__)

# "/写法": 对应的现有指令名
SLASH_MENU_COMMANDS: dict[str, str] = {
    "/修仙": "修仙帮助",
    "/修仙帮助": "修仙帮助",
    "/菜单": "菜单",
    "/修炼": "修炼",
    "/突破": "突破",
    "/历练": "历练帮助",
    "/宗门": "我的宗门",
    "/宠物": "我的宠物",
}


def loaded_matchers() -> list:
    """Every matcher that belongs to a loaded plugin."""
    import nonebot

    return [matcher for plugin in nonebot.get_loaded_plugins() for matcher in plugin.matcher]


def registered_command_names(matchers=None) -> set[str]:
    """Every command name and alias the given matchers answer to."""
    names: set[str] = set()
    for matcher in loaded_matchers() if matchers is None else matchers:
        for checker in matcher.rule.checkers:
            # A checker is the CommandRule itself, or a bound method of one.
            call = getattr(checker, "call", None)
            for rule in (call, getattr(call, "__self__", None)):
                # Each name is stored as a tuple of words, e.g. ("修炼",).
                names.update(" ".join(name) for name in (getattr(rule, "cmds", None) or ()))
    return names


def register_slash_menu_commands(matchers=None) -> dict[str, str]:
    """Point every "/xxx" in SLASH_MENU_COMMANDS at its command.

    Returns the entries that were registered. An entry whose target is not a
    registered command is logged and skipped, so a typo cannot break startup.
    """
    known = registered_command_names(matchers)
    registered: dict[str, str] = {}
    for slash, target in SLASH_MENU_COMMANDS.items():
        if target not in known:
            logger.warning("带斜杠的指令 %s 未生效：没有名为「%s」的指令", slash, target)
            continue
        # An empty start prefix keeps the registered name equal to the target, which
        # is what the existing matcher compares against.
        TrieRule.add_prefix(slash, TRIE_VALUE("", (target,)))
        registered[slash] = target
    return registered
