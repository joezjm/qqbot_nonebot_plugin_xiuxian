from decimal import Decimal, InvalidOperation, localcontext
import re
import unicodedata


ALL = "all"

_ALL_WORDS = {"全部", "所有", "all", "max"}
_UNIT_MULTIPLIERS = {"": 1, "万": 10 ** 4, "亿": 10 ** 8, "万亿": 10 ** 12}
_AMOUNT_PATTERN = re.compile(
    r"^(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>万亿|亿|万)?\s*(?P<suffix>灵石|枚|个|块)?$"
)


def parse_amount(text) -> int | str | None:
    """把玩家输入的数量解析成整数。

    接受 10000、1万、2.5亿、1.5万亿、1000灵石、带千位逗号和全角数字；
    「全部」「所有」「all」「max」返回 ALL。无法识别或不足 1 时返回 None。
    """
    if text is None:
        return None
    raw = str(text).strip()
    if raw.lower() in _ALL_WORDS:
        return ALL
    compact = raw.replace(",", "").replace("，", "")
    match = _AMOUNT_PATTERN.fullmatch(unicodedata.normalize("NFKC", compact))
    if not match:
        return None
    try:
        value = Decimal(match["number"]) * _UNIT_MULTIPLIERS[match["unit"] or ""]
    except InvalidOperation:
        return None
    if value < 1 or value != value.to_integral_value():
        return None
    return int(value)


def format_number(num):
    """核心格式化逻辑：处理小数和单位"""
    if num < 10000:
        # 无单位时直接返回整数（丢弃小数）
        return str(int(num))
    else:
        # 有单位时保留1位小数，并去除末尾的".0"
        formatted = f"{num:.1f}"
        if formatted.endswith(".0"):
            formatted = formatted[:-2]
        return formatted

# 每级是前一级的 1 万倍。不用「兆、京、垓」这类生僻单位：「兆」在中文里既可以是
# 100 万也可以是 1 万亿，玩家经常看不懂；「京」以上认识的人更少。
_MAX_LEVEL = 30  # 10 的 120 次方，超过后不再进位


def _unit_name(level: int) -> str:
    """万、亿之后用组合写法：万亿、亿亿、万亿亿……"""
    if level <= 0:
        return ""
    if level == 1:
        return "万"
    return ("万" if level % 2 else "") + "亿" * (level // 2)


def number_to(num):
    """带中文单位的格式化（精确到小数点后2位）"""
    try:
        num = Decimal(str(num))
        if not num.is_finite():
            num = Decimal(0)
    except (InvalidOperation, TypeError, ValueError):
        num = Decimal(0)

    # 处理负数
    is_negative = False
    if num < 0:
        is_negative = True
        num = num.copy_abs()

    def convert(n, level):
        if level >= _MAX_LEVEL or n < 10000:
            return n, level
        return convert(n / 10000, level + 1)

    with localcontext() as context:
        context.prec = max(28, len(num.as_tuple().digits))
        num, level = convert(num, 0)

        # 特殊处理：当小数部分为0时显示整数，否则保留1-2位小数
        if num == int(num):
            formatted_num = str(int(num))
        else:
            temp = round(num, 1)
            if temp == int(temp):
                formatted_num = str(int(temp))
            else:
                formatted_num = "{0:.2f}".format(num).rstrip('0').rstrip('.')

    result = f"{formatted_num}{_unit_name(level)}"

    # 如果是负数，添加负号
    if is_negative:
        result = f"-{result}"

    return result
