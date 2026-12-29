"""M0-3 计算抽取回归：`我的修为` / `我的状态` / `日常` / `我的修仙信息` 回复逐字不变。

金样 ``tests/fixtures/player_web_extraction_golden.json`` 由抽取前的代码在同一批
场景下生成；这里驱动真实 handler（只替换数据读取边界），比较正文与按钮参数。
"""
from __future__ import annotations

import asyncio
import json
import unittest
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

GOLDEN_PATH = Path(__file__).resolve().parent / "fixtures" / "player_web_extraction_golden.json"

LEVELS = ["江湖好手", "感气境初期", "感气境中期", "练气境初期", "筑基境圆满"]
LEVEL_DATA = {
    "江湖好手": {"spend": 1, "power": 100},
    "感气境初期": {"spend": 0.9, "power": 1000},
    "感气境中期": {"spend": 0.8, "power": 25000},
    "练气境初期": {"spend": 0.7, "power": 10**22},
    "筑基境圆满": {"spend": 0.5, "power": 10**30},
}
LEVEL_RATE = {"江湖好手": 90, "感气境初期": 80, "感气境中期": 70, "练气境初期": 60, "筑基境圆满": 5}


def _ensure_nonebot():
    import nonebot

    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init(command_start={"", "/"}, superusers={"900003"}, log_level="ERROR")


def _buff_module():
    _ensure_nonebot()
    from nonebot_plugin_xiuxian_2.features.buff.presentation import buff_commands

    return buff_commands


def _user_info_module():
    _ensure_nonebot()
    from nonebot_plugin_xiuxian_2.features.info.presentation import user_info

    return user_info


class BuffStub:
    def __init__(self, buff_info=None, main=None, raise_buff_info=False):
        self._buff_info = buff_info
        self._main = main
        self._raise = raise_buff_info
        self.buff_info_reads = 0

    @property
    def BuffInfo(self):
        self.buff_info_reads += 1
        if self._raise:
            raise RuntimeError("buff info unavailable")
        return self._buff_info

    def get_user_main_buff_data(self):
        return self._main


def _manager(root_rate=1.0):
    manager = Mock()
    manager.get_root_rate.return_value = root_rate
    manager.get_level_power.side_effect = lambda name: LEVEL_DATA[name]["power"]
    return manager


def _common_patches(stack, module, profile, *, manager, jsondata=True):
    bot = SimpleNamespace(self_id="bot")
    stack.enter_context(patch.object(module, "assign_bot", AsyncMock(return_value=(bot, None))))
    stack.enter_context(patch.object(module, "check_user", return_value=(True, profile, "")))
    stack.enter_context(patch.object(module, "_sql_message", return_value=manager))
    stack.enter_context(patch.object(module, "OtherSet", return_value=SimpleNamespace(level=list(LEVELS))))
    if jsondata:
        stack.enter_context(patch.object(module.jsondata, "level_data", return_value=dict(LEVEL_DATA)))
        stack.enter_context(patch.object(module.jsondata, "level_rate_data", return_value=dict(LEVEL_RATE)))
    return bot


def _finished():
    from nonebot.exception import FinishedException

    return FinishedException


async def _call(matcher, bot):
    from nonebot.exception import FinishedException

    try:
        await matcher.handlers[0].call(bot, SimpleNamespace())
    except FinishedException:
        pass


def _sent(handle_send):
    call = handle_send.await_args
    kwargs = {key: value for key, value in call.kwargs.items()}
    return {"text": call.args[2], "kwargs": json.loads(json.dumps(kwargs, ensure_ascii=False, default=str))}


# ---------------------------------------------------------------- 我的修为

MY_EXP_CASES = {
    "mid_need_exp": dict(
        profile={"user_id": "u-1", "level": "感气境初期", "level_up_rate": 3, "root_type": "天灵根",
                 "root_level": 0, "exp": 800},
        buff=dict(buff_info={"blessed_spot": 2}, main={"number": 4, "ratebuff": 0.25, "clo_exp": 0.1}),
        root_rate=1.5, closing_exp=60,
    ),
    "can_break": dict(
        profile={"user_id": "u-1", "level": "感气境中期", "level_up_rate": 0, "root_type": "天灵根",
                 "root_level": 0, "exp": 30000},
        buff=dict(buff_info={"blessed_spot": 0}, main=None),
        root_rate=1, closing_exp=10,
    ),
    "huge_exp": dict(
        profile={"user_id": "u-1", "level": "练气境初期", "level_up_rate": "2", "root_type": "天灵根",
                 "root_level": 0, "exp": "123456789012345678901"},
        buff=dict(buff_info=None, main={"number": 1, "ratebuff": 0, "clo_exp": 0}),
        root_rate=2, closing_exp=10**6,
    ),
    "top_level": dict(
        profile={"user_id": "u-1", "level": "筑基境圆满", "level_up_rate": 1, "root_type": "天灵根",
                 "root_level": 0, "exp": 10**31},
        buff=dict(buff_info={"blessed_spot": 1}, main=None, raise_buff_info=True),
        root_rate=1, closing_exp=10,
    ),
    "unknown_level_fails": dict(
        profile={"user_id": "u-1", "level": "不存在境界", "level_up_rate": 1, "root_type": "天灵根",
                 "root_level": 0, "exp": 1},
        buff=dict(buff_info={}, main=None),
        root_rate=1, closing_exp=10,
    ),
}


async def _run_my_exp(case):
    module = _buff_module()
    with ExitStack() as stack:
        bot = _common_patches(stack, module, dict(case["profile"]), manager=_manager(case["root_rate"]))
        buff = BuffStub(**case["buff"])
        stack.enter_context(patch.object(module, "UserBuffDate", return_value=buff))
        stack.enter_context(patch.object(module, "XiuConfig", return_value=SimpleNamespace(closing_exp=case["closing_exp"])))
        handle_send = stack.enter_context(patch.object(module, "handle_send", AsyncMock()))
        stack.enter_context(patch.object(module.my_exp, "finish", AsyncMock(side_effect=_finished())))
        stack.enter_context(patch.object(module.logger, "exception"))
        await _call(module.my_exp, bot)
    return _sent(handle_send)


# ---------------------------------------------------------------- 我的状态

FULL_ATTR = {
    "current_hp": 4321, "current_mp": 1200, "max_hp": 9000, "max_mp": 2400, "final_atk": 15000,
    "crit_rate": 0.1234, "crit_damage": 1.75, "damage_reduction": 0.205, "crit_resist": 0.05,
    "crit_damage_reduction": 0.031, "armor_penetration": 0.07, "speed": 133, "boss_damage_bonus": 0.12,
    "accessory_effect": {"hp_pct": 0.05, "atk_pct": 0.03, "crit_rate": 0.01, "crit_damage": 0.1,
                         "dmg_reduction": 0.02, "crit_resist": 0.04, "speed": 12, "speed_pct": 0.015},
    "set_bonus_effects": [
        {"set": "烈阳", "pieces": 2, "type": "attack", "value": 0.08},
        {"set": "幻影", "pieces": 4, "type": "dodge", "value": 15},
        {"set": "未知套", "pieces": 2, "type": "mystery", "value": 0.5},
    ],
}

MIND_STATE_CASES = {
    "full": dict(
        profile={"user_id": "u-1", "user_name": "测试道友", "level": "感气境初期", "level_up_rate": 2,
                 "root_type": "天灵根", "root_level": 0, "exp": 600, "atkpractice": 3, "hppractice": 2,
                 "mppractice": 1},
        attr=FULL_ATTR, dual="on", buff=dict(buff_info={"blessed_spot": 3}, main={"number": 5, "ratebuff": 0.2}),
        root_rate=1.2,
    ),
    "plain_top": dict(
        profile={"user_id": "u-1", "user_name": "顶级道友", "level": "筑基境圆满", "level_up_rate": 0,
                 "root_type": "天灵根", "root_level": 0, "exp": 10**31, "atkpractice": 0, "hppractice": 0,
                 "mppractice": 0},
        attr={"current_hp": 1, "current_mp": 2, "max_hp": 3, "max_mp": 4, "final_atk": 5, "crit_rate": 0,
              "damage_reduction": 0},
        dual="weird", buff=dict(buff_info={}, main=None), root_rate=1,
    ),
    "can_break": dict(
        profile={"user_id": "u-1", "user_name": "破境道友", "level": "感气境中期", "level_up_rate": 1,
                 "root_type": "天灵根", "root_level": 0, "exp": 30000, "atkpractice": 1, "hppractice": 1,
                 "mppractice": 1},
        attr=dict(FULL_ATTR, accessory_effect={}, set_bonus_effects=[]), dual="refusal",
        buff=dict(buff_info={"blessed_spot": 0}, main=None), root_rate=0.8,
    ),
    "attr_missing": dict(
        profile={"user_id": "u-1", "user_name": "无属性", "level": "感气境初期", "level_up_rate": 0,
                 "root_type": "天灵根", "root_level": 0, "exp": 1, "atkpractice": 0, "hppractice": 0,
                 "mppractice": 0},
        attr=None, dual="off", buff=dict(buff_info={}, main=None), root_rate=1,
    ),
}


async def _run_mind_state(case):
    module = _buff_module()
    with ExitStack() as stack:
        bot = _common_patches(stack, module, dict(case["profile"]), manager=_manager(case["root_rate"]))
        buff = BuffStub(**case["buff"])
        stack.enter_context(patch.object(module, "UserBuffDate", return_value=buff))
        touched = stack.enter_context(patch.object(module, "update_last_check_info_time"))
        stack.enter_context(patch.object(module, "load_player_user", return_value=case["dual"]))
        stack.enter_context(patch.object(module, "get_base_attributes", return_value={"base": 1}))
        stack.enter_context(patch.object(module, "get_player_attributes", return_value=case["attr"]))
        handle_send = stack.enter_context(patch.object(module, "handle_send", AsyncMock()))
        stack.enter_context(patch.object(module.mind_state, "finish", AsyncMock(side_effect=_finished())))
        await _call(module.mind_state, bot)
    result = _sent(handle_send)
    result["touched"] = [list(call.args) for call in touched.call_args_list]
    return result


# ---------------------------------------------------------------- 日常

FIXED_NOW = datetime(2026, 12, 29, 10, 20, 0, tzinfo=timezone.utc)


class _Rift:
    def __init__(self, users, rank=0):
        self.l_user_id = users
        self.rank = rank


DAILY_CASES = {
    "all_todo": dict(
        profile={"user_id": "u-1", "is_sign": 0, "sect_id": 7, "sect_task": 1, "sect_contribution": 99999,
                 "sect_elixir_get": 0, "level": "感气境中期"},
        two_used=0, impart_two=1.5, main_two={"two_buff": 1}, field={"收取时间": "2026-12-27 00:00:00"},
        task_limit=3, active_task=None, work=5, pk=None, sect={"elixir_room_level": 2}, elixir_need=100,
        battle=0, rift=_Rift([]), cd=None, rift_info=None, elapsed=0, training_last=None,
        illusion={"today_choice": None, "last_participate": None}, dungeon={"dungeon_status": "not_started"},
    ),
    "mixed_progress": dict(
        profile={"user_id": "u-1", "is_sign": 1, "sect_id": 7, "sect_task": 1, "sect_contribution": 1,
                 "sect_elixir_get": 0, "level": "感气境中期"},
        two_used=3, impart_two=0, main_two=None, field={"收取时间": "2026-12-29 09:00:00"},
        task_limit=3, active_task={"任务名称": "清剿妖兽"}, work=0,
        pk={"pk_num": 0, "impart_num": 4}, sect={"elixir_room_level": 1}, elixir_need=100,
        battle=30, rift=_Rift([]), cd={"type": 3, "create_time": "2026-12-29 10:00:00"},
        rift_info={"name": "灵脉秘境", "time": 50}, elapsed=12,
        training_last=datetime(2026, 12, 29, 10, 5, 0, tzinfo=timezone.utc),
        illusion={"today_choice": 2, "last_participate": "2026-12-29 09:00:00"},
        dungeon={"dungeon_status": "exploring", "current_layer": 2, "total_layers": 5},
    ),
    "done_and_blocked": dict(
        profile={"user_id": "u-1", "is_sign": 1, "sect_id": 7, "sect_task": 3, "sect_contribution": 1,
                 "sect_elixir_get": 1, "level": "练气境初期"},
        two_used=1, impart_two=0.4, main_two={"two_buff": 0.7}, field={},
        task_limit=3, active_task=None, work=2, pk={"pk_num": 3, "impart_num": 0},
        sect={"elixir_room_level": 0}, elixir_need=100, battle=12, rift=_Rift(["u-1"]),
        cd={"type": 0}, rift_info=None, elapsed=0,
        training_last=datetime(2026, 12, 29, 8, 5, 0, tzinfo=timezone.utc),
        illusion={"today_choice": None, "last_participate": "2026-12-28 07:00:00"},
        dungeon={"dungeon_status": "completed", "current_layer": 5, "total_layers": 5},
    ),
    "no_sect_no_rift": dict(
        profile={"user_id": "u-1", "is_sign": 0, "sect_id": None, "sect_task": 0, "sect_contribution": 0,
                 "sect_elixir_get": 0, "level": "江湖好手"},
        two_used=0, impart_two=0, main_two=None, field={"收取时间": "0"},
        task_limit=3, active_task=None, work=3, pk=None, sect=None, elixir_need=100, battle=5,
        rift=None, cd=None, rift_info=None, elapsed=0, training_last=None,
        illusion={"today_choice": None, "last_participate": None}, dungeon=RuntimeError("no dungeon"),
    ),
    "rift_settle_and_rank_block": dict(
        profile={"user_id": "u-1", "is_sign": 0, "sect_id": 7, "sect_task": 0, "sect_contribution": 500,
                 "sect_elixir_get": 0, "level": "江湖好手"},
        two_used=0, impart_two=0, main_two=None, field={"收取时间": "2026-12-28 10:20:00"},
        task_limit=2, active_task=None, work=1, pk=None, sect={"elixir_room_level": 1}, elixir_need=100,
        battle=0, rift=_Rift([], rank=0), cd={"type": 3, "create_time": "2026-12-29 09:00:00"},
        rift_info={"name": "古战场", "time": 30}, elapsed=80, training_last=None,
        illusion={"today_choice": None, "last_participate": None}, dungeon=None,
    ),
    "rift_rank_block": dict(
        profile={"user_id": "u-1", "is_sign": 0, "sect_id": None, "sect_task": 0, "sect_contribution": 0,
                 "sect_elixir_get": 0, "level": "江湖好手"},
        two_used=0, impart_two=0, main_two=None, field={},
        task_limit=2, active_task=None, work=1, pk=None, sect=None, elixir_need=100,
        battle=0, rift=_Rift([], rank=1), cd=None, rift_info=None, elapsed=0, training_last=None,
        illusion={"today_choice": None, "last_participate": None}, dungeon={"dungeon_status": "weird"},
    ),
}


def _daily_patches(stack, module, case):
    from nonebot_plugin_xiuxian_2.infrastructure import clock_parsing

    profile = dict(case["profile"])
    bot = SimpleNamespace(self_id="bot")
    stack.enter_context(patch.object(module, "assign_bot", AsyncMock(return_value=(bot, None))))
    stack.enter_context(patch.object(module, "check_user", return_value=(True, profile, "")))
    stack.enter_context(patch.object(module, "two_exp_cd", SimpleNamespace(find_user=Mock(return_value=case["two_used"]))))
    impart = None if case["impart_two"] is None else {"impart_two_exp": case["impart_two"]}
    stack.enter_context(patch.object(module, "xiuxian_impart", SimpleNamespace(
        get_user_impart_info_with_id=Mock(return_value=impart))))
    stack.enter_context(patch.object(module, "UserBuffDate", return_value=BuffStub(buff_info={}, main=case["main_two"])))
    stack.enter_context(patch.object(module, "get_player_info", return_value=dict(case["field"])))
    stack.enter_context(patch.object(module, "runtime_clock", SimpleNamespace(now=lambda: FIXED_NOW)))
    config = {"每日宗门任务次上限": case["task_limit"], "宗门丹房参数": {"领取贡献度要求": case["elixir_need"]}}
    stack.enter_context(patch.object(module, "get_config", return_value=config))
    stack.enter_context(patch.object(module, "get_user_sect_task", return_value=case["active_task"]))
    manager = Mock()
    manager.get_work_num.return_value = case["work"]
    manager.get_sect_info.return_value = case["sect"]
    manager.get_user_cd.return_value = case["cd"]
    stack.enter_context(patch.object(module, "_sql_message", return_value=manager))
    stack.enter_context(patch.object(module, "impart_pk", SimpleNamespace(find_user_data=Mock(return_value=case["pk"]))))
    stack.enter_context(patch.object(module, "boss_limit", SimpleNamespace(get_battle_count=Mock(return_value=case["battle"]))))
    rifts = {} if case["rift"] is None else {module.GLOBAL_RIFT_KEY: case["rift"]}
    stack.enter_context(patch.object(module, "group_rift", rifts))
    stack.enter_context(patch.object(module, "read_rift_data", return_value=case["rift_info"]))
    stack.enter_context(patch.object(clock_parsing, "elapsed_minutes_from_cd_time", return_value=case["elapsed"]))
    stack.enter_context(patch.object(module, "training_limit", SimpleNamespace(
        get_user_training_info=Mock(return_value={"last_time": case["training_last"]}))))
    illusion = SimpleNamespace(
        get_or_create_user_illusion_info=Mock(return_value=dict(case["illusion"])),
        _check_reset=Mock(return_value=False),
    )
    stack.enter_context(patch.object(module, "IllusionData", illusion))
    dungeon = case["dungeon"]
    reader = Mock(side_effect=dungeon) if isinstance(dungeon, Exception) else Mock(return_value=dungeon)
    stack.enter_context(patch.object(module, "dungeon_manager", SimpleNamespace(get_player_status=reader)))
    return bot


async def _run_daily(case):
    module = _buff_module()
    with ExitStack() as stack:
        bot = _daily_patches(stack, module, case)
        handle_send = stack.enter_context(patch.object(module, "handle_send", AsyncMock()))
        stack.enter_context(patch.object(module.daily_info, "finish", AsyncMock(side_effect=_finished())))
        await _call(module.daily_info, bot)
    return _sent(handle_send)


# ---------------------------------------------------------------- 我的修仙信息

PROFILE_CASES = {
    "rich": dict(
        profile={"user_id": "u-1", "user_name": "测试道友", "id": 42, "root_type": "天灵根", "root_level": 0,
                 "level": "感气境初期", "sect_id": 7, "sect_position": 2, "exp": 800, "stone": 123456789,
                 "root": "金木", "atk": 30, "hp": 100, "mp": 50, "level_up_rate": 2, "atkpractice": 1,
                 "hppractice": 2, "mppractice": 3},
        partner={"partner_id": "p-1", "affection": 6000}, mentor={"mentor_id": "m-1", "apprentice_ids": ["a1", "a2", "a3", "a4"]},
        apprentices=["a1", "a2", "a3", "a4"],
        names={"p-1": "道侣甲", "m-1": "师父乙", "a1": "徒一", "a2": "徒二", "a3": "徒三", "a4": "徒四"},
        sect_name="青云宗", positions={"2": {"title": "长老"}}, natal={"name": "斩仙飞刀", "level": 7},
        title="天命之子", main={"name": "主功", "level": "天阶", "number": 6}, attr={"final_atk": 4567},
        rank=(3, 9), root_rate=1.25,
    ),
    "plain_top": dict(
        profile={"user_id": "u-1", "user_name": "", "id": 1, "root_type": "天灵根", "root_level": 0,
                 "level": "筑基境圆满", "sect_id": None, "sect_position": None, "exp": 10**31, "stone": 0,
                 "root": "无", "atk": 77, "hp": 1, "mp": 1, "level_up_rate": 0, "atkpractice": 0,
                 "hppractice": 0, "mppractice": 0},
        partner={}, mentor={"mentor_id": None, "apprentice_ids": []}, apprentices=[], names={},
        sect_name=None, positions={}, natal=None, title="", main=None, attr=None, rank=(1, 1), root_rate=1,
    ),
    "orphan_relations": dict(
        profile={"user_id": "u-1", "user_name": "孤影", "id": 5, "root_type": "天灵根", "root_level": 0,
                 "level": "感气境中期", "sect_id": 9, "sect_position": None, "exp": 30000, "stone": 5,
                 "root": "水", "atk": 1, "hp": 1, "mp": 1, "level_up_rate": 1, "atkpractice": 0,
                 "hppractice": 0, "mppractice": 0},
        partner={"partner_id": "gone", "affection": 50}, mentor={"mentor_id": "gone-m", "apprentice_ids": []},
        apprentices=[], names={}, sect_name=None, positions={}, natal=None, title=None, main=None,
        attr={"final_atk": 2}, rank=(10, 20), root_rate=0.5,
    ),
}


async def _run_profile(case):
    module = _user_info_module()
    manager = _manager(case["root_rate"])
    manager.get_user_names_by_ids.side_effect = lambda ids: {k: v for k, v in case["names"].items() if k in ids}
    buff = Mock()
    buff.get_user_main_buff_data.return_value = case["main"]
    for name in ("sub", "sec", "effect1", "effect2"):
        getattr(buff, f"get_user_{name}_buff_data").return_value = None
    buff.get_user_weapon_data.return_value = {"name": "青锋", "level": "玄阶"}
    buff.get_user_armor_buff_data.return_value = None
    sect_repo = Mock()
    sect_repo.return_value.get_name_by_id.return_value = case["sect_name"]
    natal = Mock()
    natal.read_existing_data.return_value = case["natal"]
    with ExitStack() as stack:
        stack.enter_context(patch.object(module, "_sql_message", return_value=manager))
        stack.enter_context(patch.object(module, "run_exact_rank_read", AsyncMock(return_value=case["rank"])))
        stack.enter_context(patch.object(module, "get_player_attributes", return_value=case["attr"]))
        stack.enter_context(patch.object(module, "OtherSet", return_value=SimpleNamespace(level=list(LEVELS))))
        stack.enter_context(patch.object(module, "UserBuffDate", return_value=buff))
        stack.enter_context(patch.object(module, "load_partner", return_value=dict(case["partner"])))
        stack.enter_context(patch.object(module, "load_mentor", return_value=dict(case["mentor"])))
        stack.enter_context(patch.object(module, "get_display_apprentice_ids", return_value=list(case["apprentices"])))
        touched = stack.enter_context(patch.object(module, "update_last_check_info_time"))
        stack.enter_context(patch.object(module, "NatalTreasure", natal))
        stack.enter_context(patch.object(module, "SectInfoSqlRepository", sect_repo))
        stack.enter_context(patch.object(module, "get_equipped_title_display", return_value=case["title"]))
        stack.enter_context(patch.object(module.jsondata, "level_data", return_value=dict(LEVEL_DATA)))
        stack.enter_context(patch.object(module.jsondata, "level_rate_data", return_value=dict(LEVEL_RATE)))
        stack.enter_context(patch.object(module.jsondata, "sect_config_data", return_value=dict(case["positions"])))
        detail, text = await module.get_user_xiuxian_info(
            "u-1", user_info=dict(case["profile"]), equipped_title_id="t-1"
        )
    return {"detail": detail, "text": text, "touched": [list(call.args) for call in touched.call_args_list]}


async def collect_outputs() -> dict:
    outputs: dict = {}
    for group, cases, runner in (
        ("my_exp", MY_EXP_CASES, _run_my_exp),
        ("mind_state", MIND_STATE_CASES, _run_mind_state),
        ("daily", DAILY_CASES, _run_daily),
        ("profile", PROFILE_CASES, _run_profile),
    ):
        for name, case in cases.items():
            outputs[f"{group}.{name}"] = await runner(case)
    return json.loads(json.dumps(outputs, ensure_ascii=False, default=str))


class ExtractionGoldenTests(unittest.TestCase):
    def test_replies_match_pre_extraction_golden(self):
        golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        actual = asyncio.run(collect_outputs())
        self.assertEqual(sorted(golden), sorted(actual))
        for key in golden:
            with self.subTest(case=key):
                self.assertEqual(golden[key], actual[key])


if __name__ == "__main__":
    unittest.main()
