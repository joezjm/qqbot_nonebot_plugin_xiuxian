"""“去 QQ”指令对照表（技术方案 8.1）。

网页只读：需要操作时，只给出完整指令文本，由玩家复制后回到 QQ 私聊发送。
- 模板首词必须是已注册的普通用户指令（``tests/test_player_web_guide_commands.py`` 校验）；
- ``use_item`` 的物品名由服务端从玩家背包取，数量为 1 至可用上限的整数；
  物品名含空白字符时不生成（``使用`` 按空白切分参数）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_BLANK = re.compile(r"\s")


@dataclass(frozen=True)
class GuideCommand:
    key: str
    label: str
    template: str
    hint: str = ""

    def to_dict(self) -> dict:
        data = {"key": self.key, "label": self.label, "template": self.template}
        if self.hint:
            data["hint"] = self.hint
        return data


CONFIRM_USE_HINT = "按 QQ 提示再发送「确认使用」"
SETTLE_HINT = "以 QQ 中的结算为准"

GUIDES: tuple[GuideCommand, ...] = (
    GuideCommand("training", "修炼", "修炼", SETTLE_HINT),
    GuideCommand("closing", "闭关", "闭关"),
    GuideCommand("closing_out", "出关", "出关", SETTLE_HINT),
    GuideCommand("breakthrough_direct", "直接突破", "直接突破", "失败将损失部分修为，" + SETTLE_HINT),
    GuideCommand("breakthrough_dr", "渡厄突破", "渡厄突破", "消耗渡厄丹，" + SETTLE_HINT),
    GuideCommand("breakthrough_drjd", "渡厄金丹突破", "渡厄金丹突破", "消耗渡厄金丹，" + SETTLE_HINT),
    GuideCommand("use_item", "使用物品", "使用 {item_name} {quantity}", SETTLE_HINT),
    GuideCommand("web_entry", "重新获取链接", "网页"),
    GuideCommand("daily_sign", "修仙签到", "修仙签到"),
    GuideCommand("daily_field", "灵田收取", "灵田收取"),
    GuideCommand("daily_sect_task", "宗门任务", "宗门任务接取"),
    GuideCommand("daily_sect_elixir", "宗门丹药", "宗门丹药领取"),
    GuideCommand("daily_work", "悬赏令", "悬赏令查看"),
    GuideCommand("daily_rift", "探索秘境", "探索秘境"),
    GuideCommand("daily_rift_settle", "秘境结算", "秘境结算"),
    GuideCommand("daily_training", "历练", "开始历练"),
    GuideCommand("daily_dual", "双修", "双修", "需在 QQ 中指定双修对象"),
)
GUIDE_INDEX = {guide.key: guide for guide in GUIDES}

# 日常待办 → 指令键（只有这些项给指令；其余待办只显示状态）。
_DAILY_GUIDE_KEYS = {
    "sign": "daily_sign",
    "field": "daily_field",
    "sect_task": "daily_sect_task",
    "sect_elixir": "daily_sect_elixir",
    "work": "daily_work",
    "training": "daily_training",
    "dual": "daily_dual",
}
_RIFT_SETTLE_TEXT = "可结算"


def daily_guide_key(item_key: str, text: str) -> str | None:
    """日常 ``todo`` 项对应的指令键；秘境按“可结算 / 可探索”区分。"""
    if item_key == "rift":
        return "daily_rift_settle" if _RIFT_SETTLE_TEXT in str(text or "") else "daily_rift"
    return _DAILY_GUIDE_KEYS.get(item_key)


def guides_payload() -> list[dict]:
    return [guide.to_dict() for guide in GUIDES]


def item_name_usable(item_name: object) -> bool:
    name = str(item_name or "")
    return bool(name) and not _BLANK.search(name)


def use_item_command(item_name: object, quantity: object, max_quantity: object) -> str | None:
    """``使用 {item_name} {quantity}``；名称含空白、数量越界或非整数时返回 ``None``。"""
    if not item_name_usable(item_name):
        return None
    if isinstance(quantity, bool) or isinstance(max_quantity, bool):
        return None
    try:
        count = int(quantity)
        limit = int(max_quantity)
    except (TypeError, ValueError):
        return None
    if str(quantity).strip() != str(count) or count < 1 or count > limit:
        return None
    return GUIDE_INDEX["use_item"].template.format(item_name=str(item_name), quantity=count)


def command_heads() -> dict[str, str]:
    """各模板首词（校验注册用）。"""
    return {guide.key: guide.template.split()[0] for guide in GUIDES}


__all__ = [
    "CONFIRM_USE_HINT",
    "GUIDES",
    "GUIDE_INDEX",
    "GuideCommand",
    "command_heads",
    "daily_guide_key",
    "guides_payload",
    "item_name_usable",
    "use_item_command",
]
