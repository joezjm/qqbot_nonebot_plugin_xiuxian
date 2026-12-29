"""``日常`` 13 项状态计算（QQ 指令与玩家网页共用）。

判定与文案原样从 ``buff_commands.daily_info_`` 移出；各项数据经 ``readers`` 注入：
QQ 侧传原有读法（含幻境建档、副本初始化等原有写入），网页侧传只读读法。
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Protocol

from ...infrastructure.config.main import convert_rank
from ..info.status_card import is_can_do_line
from ..mixelixir.harvest_rules import field_status_text
from .relation_utils import whole_count_limit

# 显示顺序（与 QQ 回复一致）：键、标题
DAILY_ITEMS: tuple[tuple[str, str], ...] = (
    ("sign", "修仙签到"),
    ("field", "灵田状态"),
    ("rift", "秘境状态"),
    ("sect_task", "宗门任务"),
    ("sect_elixir", "宗门丹药"),
    ("work", "悬赏令"),
    ("battle", "讨伐次数"),
    ("dual", "双修次数"),
    ("impart_pk", "虚神界对决"),
    ("impart_explore", "虚神界探索"),
    ("training", "历练状态"),
    ("illusion", "幻境寻心"),
    ("dungeon", "副本状态"),
)
DAILY_LABELS = dict(DAILY_ITEMS)

# QQ `日常` 按钮使用的可点项（daily_action_buttons 的 flags 键）
BUTTON_FLAG_KEYS = ("sign", "work", "field", "sect_task", "sect_elixir", "rift", "training", "dual")

UNREADABLE_TEXT = "暂时无法读取"

_KIND_BY_GLYPH = (
    ("✅", "done"),
    ("❌", "fail"),
    ("⏳", "cd"),
    ("🔄", "running"),
    ("⬜", "off"),
)


class DailyReaders(Protocol):
    dual_base_limit: Any
    work_limit: Any
    battle_limit: Any

    def now(self): ...
    def dual_used(self, user_id): ...
    def impart_info(self, user_id): ...
    def main_buff(self, user_id): ...
    def mix_elixir_info(self, user_id): ...
    def sect_config(self): ...
    def active_sect_task(self, user_id): ...
    def work_num(self, user_id): ...
    def impart_pk_data(self, user_id): ...
    def sect_info(self, sect_id): ...
    def battle_count(self, user_id): ...
    def current_rift(self): ...
    def user_cd(self, user_id): ...
    def rift_info(self, user_id): ...
    def training_info(self, user_id): ...
    def illusion_info(self, user_id): ...
    def dungeon_status(self, user_id): ...


def daily_kind(text: str) -> str:
    """``done`` / ``todo`` / ``cd`` / ``running`` / ``fail`` / ``off``，``todo`` 与 QQ 日常按钮同一规则。"""
    if is_can_do_line(text):
        return "todo"
    value = str(text or "")
    for glyph, kind in _KIND_BY_GLYPH:
        if glyph in value:
            return kind
    return "off"


@dataclass(frozen=True)
class DailyItem:
    key: str
    label: str
    kind: str
    text: str
    ok: bool = True


@dataclass(frozen=True)
class DailyStatus:
    items: tuple[DailyItem, ...]

    def text(self, key: str) -> str:
        return self._by_key()[key].text

    def _by_key(self) -> dict[str, DailyItem]:
        return {item.key: item for item in self.items}

    @property
    def todo_count(self) -> int:
        return sum(1 for item in self.items if item.kind == "todo")

    def button_flags(self) -> dict[str, bool]:
        by_key = self._by_key()
        return {key: is_can_do_line(by_key[key].text) for key in BUTTON_FLAG_KEYS}


def _sign(user_info, readers, user_id):
    # 1. 获取签到状态信息
    sign_status = user_info['is_sign']
    if sign_status == 1:
        sign_msg = "✅ 今日已签到"
    else:
        sign_msg = "❗ 今日未签到"
    return sign_msg


def _dual(user_info, readers, user_id):
    # 2. 获取双修次数信息
    limt = readers.dual_used(user_id)
    impart_data = readers.impart_info(user_id)
    impart_two_exp = impart_data['impart_two_exp'] if impart_data is not None else 0
    main_two_data = readers.main_buff(user_id)
    main_two = main_two_data['two_buff'] if main_two_data is not None else 0
    max_two_exp = whole_count_limit(readers.dual_base_limit, impart_two_exp, main_two)
    remaining_two_exp = max(max_two_exp - limt, 0)
    if remaining_two_exp <= 0:
        two_exp_msg = f"✅ 已用尽 0/{max_two_exp}"
    else:
        two_exp_msg = f"❗ {remaining_two_exp}/{max_two_exp}"
    return two_exp_msg


def _field(user_info, readers, user_id):
    # 3. 获取灵田收取时间信息
    mix_elixir_info = readers.mix_elixir_info(user_id)
    if mix_elixir_info and '收取时间' in mix_elixir_info:
        lingtian_msg = field_status_text(mix_elixir_info['收取时间'], readers.now())
    else:
        lingtian_msg = "⬜ 未开启"
    return lingtian_msg


def _sect_task(user_info, readers, user_id):
    # 4. 获取宗门任务信息
    if user_info['sect_id']:
        user_now_num = int(user_info['sect_task'])
        max_task_num = readers.sect_config()["每日宗门任务次上限"]
        remaining_task = max(max_task_num - user_now_num, 0)

        # 检查是否有未完成的任务
        active_sect_task = readers.active_sect_task(user_id)
        if active_sect_task:
            task_name = active_sect_task['任务名称']
            sect_task_msg = f"🔄 进行中({task_name}) {remaining_task}/{max_task_num}"
        elif remaining_task <= 0:
            sect_task_msg = f"✅ 已完成 0/{max_task_num}"
        else:
            sect_task_msg = f"❗ 可接取 {remaining_task}/{max_task_num}"
    else:
        sect_task_msg = "⬜ 未加入宗门"
    return sect_task_msg


def _work(user_info, readers, user_id):
    # 5. 获取悬赏令次数信息
    work_nums = readers.work_num(user_id)
    max_work_nums = readers.work_limit
    if work_nums <= 0:
        work_msg = "✅ 已完成"
    else:
        work_msg = f"❗ {work_nums}/{max_work_nums}"
    return work_msg


def _impart(user_info, readers, user_id):
    impart_pk_data = readers.impart_pk_data(user_id)
    return (
        _impart_pk(impart_pk_data),
        _impart_explore(impart_pk_data),
    )


def _impart_pk(impart_pk_data):
    # 6. 获取虚神界对决次数信息
    max_pk_num = 7
    if impart_pk_data:
        pk_num = impart_pk_data["pk_num"]
        if pk_num == 0:
            pk_msg = "✅ 已完成"
        else:
            pk_msg = f"❗ {pk_num}/{max_pk_num}"
    else:
        pk_msg = f"❗ {max_pk_num}/{max_pk_num}"
    return pk_msg


def _impart_explore(impart_pk_data):
    # 7. 获取虚神界探索次数信息
    max_impart_num = 10
    if impart_pk_data:
        impart_num = impart_pk_data["impart_num"]
        if impart_num == 0:
            impart_msg = "✅ 已完成"
        else:
            impart_msg = f"❗ {impart_num}/{max_impart_num}"
    else:
        impart_msg = f"❗ {max_impart_num}/{max_impart_num}"
    return impart_msg


def _sect_elixir(user_info, readers, user_id):
    # 8. 获取宗门丹药信息
    sect_id = user_info['sect_id']
    if sect_id:
        sect_info = readers.sect_info(sect_id)
        if sect_info and int(sect_info['elixir_room_level']) > 0:
            # 检查用户是否已领取今日丹药
            user_elixir_get = user_info.get('sect_elixir_get', 0)
            if user_elixir_get == 1:
                sect_elixir_msg = "✅ 已领取"
            else:
                # 检查贡献度是否足够
                if int(user_info['sect_contribution']) >= readers.sect_config()['宗门丹房参数']['领取贡献度要求']:
                    sect_elixir_msg = "❗ 可领取"
                else:
                    sect_elixir_msg = f"❌ 贡献不足(需{readers.sect_config()['宗门丹房参数']['领取贡献度要求']})"
        else:
            sect_elixir_msg = "⬜ 无丹房"
    else:
        sect_elixir_msg = "⬜ 未加入宗门"
    return sect_elixir_msg


def _battle(user_info, readers, user_id):
    # 9. 获取讨伐次数信息
    today_battle_count = readers.battle_count(user_id)
    max_battle_count = readers.battle_limit
    battle_count = max_battle_count - today_battle_count
    if battle_count == 0:
        battle_msg = "✅ 已完成"
    else:
        battle_msg = f"❗ {battle_count}/{max_battle_count}"
    return battle_msg


def _rift(user_info, readers, user_id):
    # 10. 获取秘境状态信息
    # 检查当前是否有秘境
    group_rift_data = readers.current_rift()
    rift_exists = group_rift_data is not None

    if rift_exists:
        # 检查用户是否在秘境中
        user_cd_data = readers.user_cd(user_id)
        user_in_rift = user_cd_data and user_cd_data['type'] == 3  # 状态3表示在秘境中

        # 检查用户是否已参与当前秘境
        user_participated = user_id in group_rift_data.l_user_id

        if user_in_rift:
            # 检查是否可结算
            rift_info = readers.rift_info(user_id)
            user_cd_message = readers.user_cd(user_id)
            from ...infrastructure.clock_parsing import elapsed_minutes_from_cd_time

            # create_time 可能无微秒（%H:%M:%S），不能写死 .%f
            exp_time = elapsed_minutes_from_cd_time(
                user_cd_message.get("create_time") if user_cd_message else None,
                on_error=0,
            )
            time2 = int(rift_info.get("time") or 0)

            if exp_time >= time2:
                rift_status = "❗ 可结算"
            else:
                rift_status = f"⏳ 探索{rift_info['name']} {max(0, time2 - exp_time)}分后"
        elif user_participated:
            rift_status = "✅ 已探索"
        else:
            # 检查用户是否符合进入条件
            user_rank = convert_rank(user_info["level"])[0]
            required_rank = convert_rank("感气境中期")[0] - group_rift_data.rank

            if user_rank > required_rank:
                rank_name_list = convert_rank(user_info["level"])[1]
                required_rank_name = rank_name_list[len(rank_name_list) - required_rank - 1]
                rift_status = f"❌ 境界不足(需{required_rank_name})"
            else:
                rift_status = "❗ 可探索"
    else:
        rift_status = "⬜ 无秘境"
    return rift_status


def _training(user_info, readers, user_id):
    # 11. 获取历练状态信息
    training_info = readers.training_info(user_id)
    now = readers.now()

    if training_info["last_time"]:
        last_time = training_info["last_time"]
        in_same_hour = last_time.year == now.year and last_time.month == now.month and last_time.day == now.day and last_time.hour == now.hour

        if in_same_hour:
            next_time = (last_time + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
            wait_minutes = (next_time - now).seconds // 60
            training_msg = f"⏳ 已历练({wait_minutes}分后)"
        else:
            training_msg = "❗ 可历练"
    else:
        training_msg = "❗ 可历练"
    return training_msg


def _illusion(user_info, readers, user_id):
    # 12. 获取幻境寻心状态信息（每天 8 点重置由读法处理）
    illusion_info = readers.illusion_info(user_id)

    if illusion_info["today_choice"] is not None:
        illusion_msg = "✅ 已参与"
    else:
        illusion_msg = "❗ 可参与"
    return illusion_msg


def _dungeon(user_info, readers, user_id):
    # 13. 获取副本状态信息
    dungeon_msg = "⬜ 未开始"
    try:
        # 获取玩家副本状态
        player_dungeon_data = readers.dungeon_status(user_id)

        if player_dungeon_data:
            dungeon_status = player_dungeon_data.get("dungeon_status", "not_started")
            current_layer = player_dungeon_data.get("current_layer", 0)
            total_layers = player_dungeon_data.get("total_layers", 0)

            if dungeon_status == "completed":
                dungeon_msg = f"✅ 已完成({current_layer}/{total_layers})"
            elif dungeon_status == "exploring":
                dungeon_msg = f"🔄 进行中({current_layer}/{total_layers})"
            else:
                dungeon_msg = "❗ 可挑战"
    except Exception:
        # 如果副本功能未启用或出现错误，显示默认状态
        dungeon_msg = "⬜ 未开启"
    return dungeon_msg


def build_daily_status(
    user_info: Mapping[str, Any],
    readers: DailyReaders,
    *,
    isolate_errors: bool = False,
    on_error: Callable[[str, BaseException], None] | None = None,
) -> DailyStatus:
    """按抽取前的读取顺序计算 13 项。

    ``isolate_errors=False``（QQ）：异常照旧向上抛出，由指令守卫处理。
    ``isolate_errors=True``（网页）：单项异常只把该项记为 ``off`` /“暂时无法读取”，
    并回调 ``on_error(key, exc)`` 记录日志，其余项照常。
    """
    user_id = user_info['user_id']
    texts: dict[str, str] = {}
    failed: set[str] = set()

    def run(keys, func):
        keys = (keys,) if isinstance(keys, str) else tuple(keys)
        try:
            values = func(user_info, readers, user_id)
        except Exception as exc:
            if not isolate_errors:
                raise
            for key in keys:
                failed.add(key)
                texts[key] = UNREADABLE_TEXT
            if on_error is not None:
                on_error(keys[0], exc)
            return
        values = (values,) if len(keys) == 1 else tuple(values)
        texts.update(zip(keys, values))

    run("sign", _sign)
    run("dual", _dual)
    run("field", _field)
    run("sect_task", _sect_task)
    run("work", _work)
    run(("impart_pk", "impart_explore"), _impart)
    run("sect_elixir", _sect_elixir)
    run("battle", _battle)
    run("rift", _rift)
    run("training", _training)
    run("illusion", _illusion)
    run("dungeon", _dungeon)

    items = tuple(
        DailyItem(
            key=key,
            label=label,
            kind="off" if key in failed else daily_kind(texts[key]),
            text=texts[key],
            ok=key not in failed,
        )
        for key, label in DAILY_ITEMS
    )
    return DailyStatus(items=items)


def format_daily_message(status: DailyStatus) -> str:
    """QQ ``日常`` 回复正文（与抽取前逐字一致）。"""
    t = status.text
    return f"""
**日常中心**
---
修仙签到
> {t('sign')}
灵田状态
> {t('field')}
秘境状态
> {t('rift')}
宗门任务
> {t('sect_task')}
宗门丹药
> {t('sect_elixir')}
悬赏令
> {t('work')}
讨伐次数
> {t('battle')}
双修次数
> {t('dual')}
虚神界对决
> {t('impart_pk')}
虚神界探索
> {t('impart_explore')}
历练状态
> {t('training')}
幻境寻心
> {t('illusion')}
副本状态
> {t('dungeon')}
"""


__all__ = [
    "BUTTON_FLAG_KEYS",
    "DAILY_ITEMS",
    "DAILY_LABELS",
    "DailyItem",
    "DailyReaders",
    "DailyStatus",
    "UNREADABLE_TEXT",
    "build_daily_status",
    "daily_kind",
    "format_daily_message",
]
