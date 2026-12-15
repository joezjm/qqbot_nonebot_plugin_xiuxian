# Every name that opens the main help is registered and exempted together.
#
# Importing the package connects to the database, so this checks the source.
from __future__ import annotations

import re
import unittest
from pathlib import Path

PACKAGE = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2"
COOLDOWN = PACKAGE / "adapters/nonebot/cooldown.py"
COMMANDS = PACKAGE / "features/base/presentation/base_commands.py"
EXPECTED = frozenset({"修仙帮助", "修仙菜单", "帮助", "菜单"})


def _definition(source: str) -> frozenset[str]:
    match = re.search(r"XIUXIAN_HELP_COMMANDS\s*:\s*frozenset\[str\]\s*=\s*frozenset\(\{([^}]*)\}\)", source)
    assert match, "XIUXIAN_HELP_COMMANDS is not defined as a literal set"
    return frozenset(re.findall(r'"([^"]+)"', match.group(1)))


class HelpCommandNamesTests(unittest.TestCase):
    def test_the_names(self) -> None:
        self.assertEqual(EXPECTED, _definition(COOLDOWN.read_text(encoding="utf-8")))

    def test_the_command_registers_the_other_names_as_aliases(self) -> None:
        source = COMMANDS.read_text(encoding="utf-8")
        self.assertIn('XIUXIAN_HELP_ALIASES = sorted(XIUXIAN_HELP_COMMANDS - {"修仙帮助"})', source)
        self.assertIn('on_command("修仙帮助", aliases=set(XIUXIAN_HELP_ALIASES)', source)
        self.assertIn("from ....adapters.nonebot.cooldown import XIUXIAN_HELP_COMMANDS,", source)

    def test_the_exemption_reads_the_constant(self) -> None:
        source = COOLDOWN.read_text(encoding="utf-8")
        # Four checks: the primary name, both command forms, and the primary again.
        self.assertEqual(4, len(re.findall(r"in XIUXIAN_HELP_COMMANDS", source)), "a check stopped using the constant")
        # Membership tests only; the definition of the shared constant is fine.
        self.assertEqual([], re.findall(r'in\s*\{"修仙帮助"[^}]*\}', source))


if __name__ == "__main__":
    unittest.main()
