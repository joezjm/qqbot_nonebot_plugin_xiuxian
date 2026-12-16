"""玩家输入数量的解析：宗门捐献等消耗灵石的指令共用。"""

import unittest

from nonebot_plugin_xiuxian_2.core.number_format import ALL, parse_amount


class ParseAmountTests(unittest.TestCase):
    def test_plain_numbers(self) -> None:
        for text, expected in (
            ("10000", 10000),
            (" 500 ", 500),
            ("1,000", 1000),
            ("1，000", 1000),
            ("１０００", 1000),  # 全角数字
            ("1000灵石", 1000),
            ("1000 枚", 1000),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), expected)

    def test_units(self) -> None:
        for text, expected in (
            ("1万", 10000),
            ("1.5万", 15000),
            ("2亿", 200000000),
            ("2.5亿", 250000000),
            ("1万亿", 10 ** 12),
            ("1.5万亿", 15 * 10 ** 11),
            ("３万灵石", 30000),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), expected)

    def test_all_returns_marker(self) -> None:
        for text in ("全部", "所有", "all", "MAX", " All "):
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), ALL)

    def test_unrecognized_input_returns_none(self) -> None:
        for text in ("", None, "abc", "-100", "1亿5000万", "0", "0.4", "万", "1..2", "一万"):
            with self.subTest(text=text):
                self.assertIsNone(parse_amount(text))

    def test_fractional_result_below_one_stone_is_rejected(self) -> None:
        self.assertIsNone(parse_amount("0.00001万"))
        self.assertEqual(parse_amount("0.0001万"), 1)


if __name__ == "__main__":
    unittest.main()
