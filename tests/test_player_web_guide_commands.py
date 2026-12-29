"""“去 QQ”指令对照表（技术方案 8.1）：模板首词已注册且为普通用户指令、``使用`` 指令的生成边界。"""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.player_web.guide_commands import (
    CONFIRM_USE_HINT,
    GUIDE_INDEX,
    GUIDES,
    command_heads,
    daily_guide_key,
    guides_payload,
    item_name_usable,
    use_item_command,
)

PACKAGE = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
_MATCHER_FACTORIES = {"on_command", "on_fullmatch", "on_startswith", "on_regex"}


def _literal(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def _legacy_matchers() -> tuple[set[str], list[str]]:
    """源码中直接用 NoneBot 工厂注册、且未限定 ``SUPERUSER`` 的指令名与正则。"""
    commands: set[str] = set()
    patterns: list[str] = []
    for path in (PACKAGE / "features").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name not in _MATCHER_FACTORIES:
                continue
            keywords = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            permission = keywords.get("permission")
            if permission is not None and "SUPERUSER" in ast.unparse(permission):
                continue
            first = _literal(node.args[0])
            if name == "on_regex":
                if isinstance(first, str):
                    patterns.append(first)
                continue
            values = first if isinstance(first, (set, tuple, list, frozenset)) else (first,)
            commands.update(value for value in values if isinstance(value, str))
            aliases = _literal(keywords["aliases"]) if "aliases" in keywords else None
            if aliases:
                commands.update(value for value in aliases if isinstance(value, str))
    return commands, patterns


class RegisteredCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_registry

        cls.manifest_index = build_registry().command_index()
        cls.legacy_commands, cls.legacy_patterns = _legacy_matchers()

    def test_every_template_head_is_a_registered_user_command(self) -> None:
        for key, head in command_heads().items():
            with self.subTest(key=key, head=head):
                manifest = self.manifest_index.get(head.casefold())
                if manifest is not None:
                    self.assertEqual(manifest[1], "user", f"{head} 不是普通用户指令")
                    continue
                template = GUIDE_INDEX[key].template
                registered = head in self.legacy_commands or any(
                    re.match(pattern, template) for pattern in self.legacy_patterns
                )
                self.assertTrue(registered, f"{head} 没有注册为普通用户指令")

    def test_scan_sees_known_legacy_and_regex_commands(self) -> None:
        for name in ("闭关", "出关", "使用", "双修", "直接突破", "秘境结算"):
            self.assertIn(name, self.legacy_commands)
        self.assertTrue(any(re.match(pattern, "悬赏令查看") for pattern in self.legacy_patterns))
        self.assertNotIn("重置悬赏令", self.legacy_commands)

    def test_keys_are_unique_and_payload_is_plain_data(self) -> None:
        keys = [guide.key for guide in GUIDES]
        self.assertEqual(len(keys), len(set(keys)))
        payload = guides_payload()
        self.assertEqual([item["key"] for item in payload], keys)
        for item in payload:
            self.assertEqual(set(item) - {"hint"}, {"key", "label", "template"})
            self.assertNotIn("http", item["template"])


class UseItemCommandTests(unittest.TestCase):
    def test_quantity_boundaries(self) -> None:
        self.assertEqual(use_item_command("渡厄丹", 1, 5), "使用 渡厄丹 1")
        self.assertEqual(use_item_command("渡厄丹", 5, 5), "使用 渡厄丹 5")
        self.assertEqual(use_item_command("渡厄丹", "3", 5), "使用 渡厄丹 3")
        for quantity in (0, -1, 6, "6", "1.0", 1.5, "", None, "abc", True, False):
            with self.subTest(quantity=quantity):
                self.assertIsNone(use_item_command("渡厄丹", quantity, 5))

    def test_bad_limits_and_names(self) -> None:
        self.assertIsNone(use_item_command("渡厄丹", 1, 0))
        self.assertIsNone(use_item_command("渡厄丹", 1, True))
        self.assertIsNone(use_item_command("渡厄丹", 1, None))
        for name in ("", None, "渡 厄丹", "渡厄丹\t", "渡\u3000厄丹", "\n渡厄丹"):
            with self.subTest(name=name):
                self.assertFalse(item_name_usable(name))
                self.assertIsNone(use_item_command(name, 1, 5))

    def test_hints_are_defined(self) -> None:
        self.assertIn("确认使用", CONFIRM_USE_HINT)
        self.assertIn("以 QQ 中的结算为准", GUIDE_INDEX["use_item"].hint)


class DailyGuideKeyTests(unittest.TestCase):
    def test_daily_items_map_to_commands(self) -> None:
        expected = {
            "sign": "daily_sign",
            "field": "daily_field",
            "sect_task": "daily_sect_task",
            "sect_elixir": "daily_sect_elixir",
            "work": "daily_work",
            "training": "daily_training",
            "dual": "daily_dual",
        }
        for item_key, guide_key in expected.items():
            with self.subTest(item_key=item_key):
                self.assertEqual(daily_guide_key(item_key, "❗ 可做"), guide_key)
                self.assertIn(guide_key, GUIDE_INDEX)

    def test_rift_depends_on_status_text(self) -> None:
        self.assertEqual(daily_guide_key("rift", "❗ 可结算"), "daily_rift_settle")
        self.assertEqual(daily_guide_key("rift", "❗ 可探索"), "daily_rift")
        self.assertEqual(daily_guide_key("rift", None), "daily_rift")

    def test_items_without_commands(self) -> None:
        for item_key in ("battle", "impart_pk", "impart_explore", "illusion", "dungeon", "unknown"):
            with self.subTest(item_key=item_key):
                self.assertIsNone(daily_guide_key(item_key, "❗ 可做"))


if __name__ == "__main__":
    unittest.main()
