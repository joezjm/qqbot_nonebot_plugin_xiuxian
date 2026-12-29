"""``我的状态`` 的战斗属性计算（QQ 指令与玩家网页共用，只读）。

计算段原样从 ``buff_commands.mind_state_`` 移出；读取（含 QQ 侧照旧的
``update_last_check_info_time``、建默认 buff 行）由调用方完成后注入。
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ...core.number_format import number_to

DUAL_STATUS_DISPLAY = {
    "on": "🔓 开启",
    "off": "🔒 关闭",
    "refusal": "🚫 拒绝"
}

SET_BONUS_TYPE_NAMES = {
    "attack": "攻击提升",
    "true_damage": "附加真伤",
    "shield": "开场护盾",
    "reflect": "反伤",
    "armor_pen": "护甲穿透",
    "dmg_reduction": "伤害减免",
    "crit_rate": "会心率",
    "dodge": "闪避",
    "shield_break": "护盾穿透",
    "speed_pct": "速度提升",
}


@dataclass(frozen=True)
class CombatStatus:
    name: str
    hp: Any
    mp: Any
    max_hp: int
    max_mp: int
    attack: int
    breakthrough_text: str
    breakthrough_rate: Any
    atk_practice: Any
    hp_practice: Any
    mp_practice: Any
    efficiency_percent: int
    crit_rate: float
    crit_damage: float
    damage_reduction: float
    crit_resist: float
    crit_damage_reduction: float
    armor_penetration: float
    speed: int
    boss_damage_bonus: float
    dual_status: Any
    dual_status_display: str
    accessory_lines: tuple[str, ...]
    set_bonus_lines: tuple[str, ...]

    @property
    def accessory_text(self) -> str:
        return "、".join(self.accessory_lines) if self.accessory_lines else "无"

    @property
    def set_bonus_text(self) -> str:
        return "；".join(self.set_bonus_lines) if self.set_bonus_lines else "无"


def build_combat_status(
    user_info: Mapping[str, Any],
    *,
    player_data: Mapping[str, Any],
    final_attr: Mapping[str, Any],
    buff_data: Any,
    dual_status: Any,
    root_rate: Any,
    levels: Sequence[str],
    level_power: Callable[[str], Any],
    level_data: Callable[[], Mapping[str, Any]],
    level_rate_data: Callable[[], Mapping[str, Any]],
) -> CombatStatus:
    """``player_data`` 为 handler 已组装的 ``{"道号", "气血", "真元"}``。"""
    current_status = dual_status
    user_buff_data = buff_data
    current_status_display = DUAL_STATUS_DISPLAY.get(current_status, "🔒 关闭")

    level_rate = root_rate
    realm_rate = level_data()[user_info['level']]["spend"]
    user_blessed_spot_data = user_buff_data.BuffInfo['blessed_spot'] * 0.5 if user_buff_data.BuffInfo else 0
    main_buff_data = user_buff_data.get_user_main_buff_data()

    boss_damage_bonus = float(final_attr.get("boss_damage_bonus", 0) * 100)

    main_buff_rate_buff = main_buff_data['ratebuff'] if main_buff_data is not None else 0
    leveluprate = int(user_info['level_up_rate'])
    main_buff_number = main_buff_data["number"] if main_buff_data is not None else 0

    user_attack = int(final_attr["final_atk"])
    total_crit_rate = float(final_attr["crit_rate"] * 100)
    crit_damage = float(final_attr.get("crit_damage", 1.5) * 100)
    user_js = float(final_attr["damage_reduction"] * 100)
    max_hp = int(final_attr["max_hp"])
    max_mp = int(final_attr["max_mp"])

    crit_resist = float(final_attr.get("crit_resist", 0) * 100)
    crit_damage_reduction = float(final_attr.get("crit_damage_reduction", 0) * 100)
    armor_penetration = float(final_attr.get("armor_penetration", 0) * 100)
    panel_speed = int(final_attr.get("speed", 0))

    accessory_effect = final_attr.get("accessory_effect", {}) or {}
    set_bonus_effects = final_attr.get("set_bonus_effects", []) or []

    # 饰品加成展示
    accessory_lines = []
    if accessory_effect:
        hp_pct = accessory_effect.get("hp_pct", 0)
        atk_pct = accessory_effect.get("atk_pct", 0)
        crit_rate_pct = accessory_effect.get("crit_rate", 0)
        crit_damage_pct = accessory_effect.get("crit_damage", 0)
        dmg_reduction_pct = accessory_effect.get("dmg_reduction", 0)
        crit_resist_pct = accessory_effect.get("crit_resist", 0)
        accessory_speed_flat = accessory_effect.get("speed", 0)
        accessory_speed_pct = accessory_effect.get("speed_pct", 0)

        if hp_pct:
            accessory_lines.append(f"气血+{hp_pct * 100:.2f}%")
        if atk_pct:
            accessory_lines.append(f"攻击+{atk_pct * 100:.2f}%")
        if crit_rate_pct:
            accessory_lines.append(f"会心+{crit_rate_pct * 100:.2f}%")
        if crit_damage_pct:
            accessory_lines.append(f"会伤+{crit_damage_pct * 100:.2f}%")
        if dmg_reduction_pct:
            accessory_lines.append(f"减伤+{dmg_reduction_pct * 100:.2f}%")
        if crit_resist_pct:
            accessory_lines.append(f"抗暴+{crit_resist_pct * 100:.2f}%")
        if accessory_speed_flat:
            accessory_lines.append(f"速度+{accessory_speed_flat:.0f}点")
        if accessory_speed_pct:
            accessory_lines.append(f"速度+{accessory_speed_pct * 100:.2f}%")

    # 套装效果展示
    set_bonus_lines = []
    if set_bonus_effects:
        type_name_map = SET_BONUS_TYPE_NAMES
        for sb in set_bonus_effects:
            set_name = sb.get("set", "未知")
            pieces = sb.get("pieces", 0)
            sb_type = sb.get("type", "")
            sb_value = float(sb.get("value", 0))
            show_name = type_name_map.get(sb_type, sb_type)

            if sb_type == "dodge":
                set_bonus_lines.append(f"{set_name}{pieces}件：{show_name}+{sb_value:.0f}点")
            else:
                set_bonus_lines.append(f"{set_name}{pieces}件：{show_name}+{sb_value * 100:.2f}%")

    list_all = len(levels) - 1
    now_index = levels.index(user_info['level'])
    if list_all == now_index:
        exp_meg = "👑 位面至高"
    else:
        is_updata_level = levels[now_index + 1]
        need_exp = level_power(is_updata_level)
        get_exp = need_exp - user_info['exp']
        if get_exp > 0:
            exp_meg = f"⏳ 还需{number_to(get_exp)}修为可突破！"
        else:
            exp_meg = "❗ 可突破！"

    return CombatStatus(
        name=player_data['道号'],
        hp=player_data['气血'],
        mp=player_data['真元'],
        max_hp=max_hp,
        max_mp=max_mp,
        attack=user_attack,
        breakthrough_text=exp_meg,
        breakthrough_rate=level_rate_data()[user_info['level']] + leveluprate + main_buff_number,
        atk_practice=user_info['atkpractice'],
        hp_practice=user_info['hppractice'],
        mp_practice=user_info['mppractice'],
        efficiency_percent=int(((level_rate * realm_rate) * (1 + main_buff_rate_buff) * (1 + user_blessed_spot_data)) * 100),
        crit_rate=total_crit_rate,
        crit_damage=crit_damage,
        damage_reduction=user_js,
        crit_resist=crit_resist,
        crit_damage_reduction=crit_damage_reduction,
        armor_penetration=armor_penetration,
        speed=panel_speed,
        boss_damage_bonus=boss_damage_bonus,
        dual_status=current_status,
        dual_status_display=current_status_display,
        accessory_lines=tuple(accessory_lines),
        set_bonus_lines=tuple(set_bonus_lines),
    )


def format_combat_status(status: CombatStatus) -> str:
    """QQ ``我的状态`` 回复正文（与抽取前逐字一致）。"""
    max_hp = status.max_hp
    max_mp = status.max_mp
    return f"""
**我的状态**
---
道号
> {status.name}
气血
> {number_to(status.hp)}/{number_to(max_hp)} ({((status.hp / max_hp) * 100):.2f}%)
真元
> {number_to(status.mp)}/{number_to(max_mp)} ({((status.mp / max_mp) * 100):.2f}%)
攻击
> {number_to(status.attack)}

突破状态
> {status.breakthrough_text}
突破概率
> {status.breakthrough_rate}%

攻击修炼
> {status.atk_practice}级（+{status.atk_practice * 4}%）
元血修炼
> {status.hp_practice}级（+{status.hp_practice * 5}%）
灵海修炼
> {status.mp_practice}级（+{status.mp_practice * 5}%）

修炼效率
> {status.efficiency_percent}%
会心率
> {status.crit_rate:.2f}%
会心伤害
> {status.crit_damage:.2f}%
减伤率
> {status.damage_reduction:.2f}%
抗暴率
> {status.crit_resist:.2f}%
减会伤
> {status.crit_damage_reduction:.2f}%
护甲穿透
> {status.armor_penetration:.2f}%
速度
> {status.speed}
boss增伤
> {status.boss_damage_bonus:.2f}%

双修保护
> {status.dual_status_display}
""".strip()


__all__ = [
    "CombatStatus",
    "DUAL_STATUS_DISPLAY",
    "build_combat_status",
    "format_combat_status",
]
