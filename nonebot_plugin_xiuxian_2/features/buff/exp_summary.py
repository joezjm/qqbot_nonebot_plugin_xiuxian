"""``我的修为`` 的数值计算（QQ 指令与玩家网页共用，只读）。

计算段原样从 ``buff_commands.my_exp_`` 移出；读取由调用方完成后注入，
本模块不访问数据库、不写任何状态。
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ...core.number_format import number_to
from ...infrastructure.database.number_binding import as_int_like


@dataclass(frozen=True)
class ExpSummary:
    level_name: str
    exp: int
    cap_exp: int
    next_level: str | None
    need_exp: int
    status_text: str
    breakthrough_rate: int
    efficiency: float
    exp_per_min: int

    @property
    def efficiency_percent(self) -> int:
        return int(self.efficiency * 100)

    @property
    def remaining_exp(self) -> int:
        if self.next_level is None:
            return 0
        return max(self.need_exp - self.exp, 0)


def build_exp_summary(
    user_info: Mapping[str, Any],
    *,
    buff_data: Any,
    root_rate: Any,
    levels: Sequence[str],
    level_power: Callable[[str], Any],
    closing_exp: Any,
    level_data: Callable[[], Mapping[str, Any]],
    level_rate_data: Callable[[], Mapping[str, Any]],
) -> ExpSummary:
    """``buff_data`` 为 ``UserBuffDate`` 投影；QQ 侧沿用默认构造，网页侧用 ``initialize_missing=False``。

    ``level_data`` / ``level_rate_data`` 传 ``jsondata`` 的读取函数，调用时机与抽取前一致
    （概率表读取失败仍按 0 计）。
    """
    user_msg = user_info
    level_name = user_msg.get('level') or user_info.get('level') or '未知'
    leveluprate = as_int_like(user_msg.get('level_up_rate', 0))
    main_buff_data = buff_data.get_user_main_buff_data()
    main_buff_number_buff = main_buff_data['number'] if main_buff_data is not None else 0
    main_buff_rate_buff = main_buff_data['ratebuff'] if main_buff_data is not None else 0
    main_buff_clo_exp = main_buff_data['clo_exp'] if main_buff_data is not None else 0
    level_rate = root_rate
    realm_rate = level_data()[user_info['level']]["spend"]
    blessed = 0.0
    try:
        blessed = float(buff_data.BuffInfo.get('blessed_spot') or 0) * 0.5
    except Exception:
        blessed = 0.0
    list_all = len(levels) - 1
    try:
        now_index = levels.index(user_info['level'])
    except ValueError:
        now_index = 0
    user_exp = as_int_like(user_info.get('exp', 0))
    exp_efficiency = (
        float(level_rate)
        * float(realm_rate)
        * (1 + float(main_buff_rate_buff or 0))
        * (1 + float(main_buff_clo_exp or 0))
        * (1 + blessed)
    )
    exp_per_min = as_int_like(closing_exp * exp_efficiency)

    if list_all == now_index:
        next_level = None
        need_exp = user_exp
        exp_meg = "👑 位面至高"
    else:
        is_updata_level = levels[now_index + 1]
        next_level = is_updata_level
        need_exp = as_int_like(level_power(is_updata_level))
        get_exp = need_exp - user_exp
        if get_exp > 0:
            exp_meg = f"⏳ 还需{number_to(get_exp)}修为可突破！"
        else:
            exp_meg = "❗ 可突破！"

    try:
        base_rate = int(level_rate_data()[level_name])
    except Exception:
        base_rate = 0
    next_rate = base_rate + leveluprate + as_int_like(main_buff_number_buff)

    # 上限展示：need*1.5 对超大 int 安全；用 as_int_like 避免 float 精度坑
    cap_exp = as_int_like(need_exp * 3 // 2) if need_exp else 0

    return ExpSummary(
        level_name=level_name,
        exp=user_exp,
        cap_exp=cap_exp,
        next_level=next_level,
        need_exp=need_exp,
        status_text=exp_meg,
        breakthrough_rate=next_rate,
        efficiency=exp_efficiency,
        exp_per_min=exp_per_min,
    )


def format_exp_summary(summary: ExpSummary) -> str:
    """QQ ``我的修为`` 回复正文（与抽取前逐字一致）。"""
    return (
        f"**我的修为**\n"
        f"---\n"
        f"境界\n"
        f"> {summary.level_name}\n"
        f"修为\n"
        f"> {number_to(summary.exp)}（上限{number_to(summary.cap_exp)}）\n"
        f"状态\n"
        f"> {summary.status_text}\n"
        f"概率\n"
        f"> 下一次突破成功概率为{summary.breakthrough_rate}%\n"
        f"效率\n"
        f"> {int(summary.efficiency * 100)}%\n"
        f"每分钟修为\n"
        f"> {number_to(summary.exp_per_min)}"
    )


__all__ = ["ExpSummary", "build_exp_summary", "format_exp_summary"]
