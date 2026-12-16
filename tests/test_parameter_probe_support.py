import unittest
import subprocess
import sys
from pathlib import Path
import tempfile
from types import SimpleNamespace

from tests.parameter_exception_watch import watch_handler_catches


def swallowed():
    try:
        raise ValueError("injected hidden failure")
    except Exception:
        return "fallback"


def handled_finish():
    from nonebot.exception import FinishedException
    try:
        raise FinishedException
    except Exception:
        return "normal flow"


class ParameterExceptionWatchTests(unittest.TestCase):
    def entry(self, function):
        return {"module": __name__, "command": "fixture", "matcher": SimpleNamespace(handlers=[SimpleNamespace(call=function)])}

    def test_swallowed_error_retains_context_and_traceback(self):
        with watch_handler_catches(self.entry(swallowed)) as caught:
            self.assertEqual(swallowed(), "fallback")
        self.assertEqual(len(caught), 1)
        self.assertEqual(caught[0]["command"], "fixture")
        self.assertIn("ValueError: injected hidden failure", caught[0]["traceback"])

    def test_nonebot_finish_is_normal_control_flow(self):
        with watch_handler_catches(self.entry(handled_finish)) as caught:
            handled_finish()
        self.assertEqual(caught, [])


class ParameterNumberDisplayTests(unittest.TestCase):
    def test_normal_and_oversized_asset_display(self):
        import nonebot
        nonebot.init()
        from nonebot_plugin_xiuxian_2.core.number_format import number_to
        for value, expected in ((0, "0"), (9999, "9999"), (10000, "1万"),
                                (12345, "1.23万"), (-100000000, "-1亿")):
            with self.subTest(value=value):
                self.assertEqual(number_to(value), expected)
        positive = number_to(10 ** 350 + 123)
        # 超出最高一级（10 的 120 次方 = 亿的 15 次方）时不再进位。
        self.assertTrue(positive.endswith("亿" * 15))
        self.assertEqual(number_to(-(10 ** 350 + 123)), "-" + positive)
        self.assertEqual(number_to("inf"), "0")

    def test_units_above_yi_are_written_with_wan_and_yi(self):
        from nonebot_plugin_xiuxian_2.core.number_format import number_to
        cases = (
            (10 ** 12, "1万亿"),
            (10 ** 12 + 2345 * 10 ** 8, "1.23万亿"),
            (9999 * 10 ** 12, "9999万亿"),
            (10 ** 16, "1亿亿"),
            (10 ** 20, "1万亿亿"),
            (10 ** 24, "1亿亿亿"),
            (-(10 ** 16 + 5 * 10 ** 15)), "-1.5亿亿"),
        )
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(number_to(value), expected)
        for value in (10 ** 12, 10 ** 16, 10 ** 24):
            with self.subTest(value=value):
                self.assertNotIn("兆", number_to(value))
                self.assertNotIn("京", number_to(value))


class ParameterProbeEntrypointTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
