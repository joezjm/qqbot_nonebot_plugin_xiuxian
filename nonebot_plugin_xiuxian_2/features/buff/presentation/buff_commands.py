import random
import asyncio
import re
from types import SimpleNamespace
from nonebot.log import logger
from ....paths import get_paths
from ..application import BuffApplication
from ....adapters.nonebot.command_guard import guard_command, result_failure, report_exception
from ...base.economy_application import PlayerEconomyApplication
from ...player_state.application import PlayerStateApplication
from ..pvp_battle import calculate_battle
from ....infrastructure.clock import SystemClock
from ..training_complete_repository import remaining_seconds, settlement_is_overdue
from ....infrastructure.random_source import SystemRandom
from ....infrastructure.ids import UUIDGenerator
from datetime import datetime
from ....adapters.nonebot.matchers import on_command
from ....adapters.nonebot.event_bridge import (
    Bot,
    GROUP,
    Message,
    GroupMessageEvent,
    PrivateMessageEvent,
    MessageSegment,
    get_at_user_id,
)
from ....infrastructure.database.game_storage import (
    XiuxianDateManage, OtherSet, get_player_info, 
    UserBuffDate, get_main_info_msg,
    get_user_buff, get_sec_msg, get_sub_info_msg, get_effect_info_msg,
    XIUXIAN_IMPART_BUFF, leave_harm_time,
    get_base_attributes
)
from ....infrastructure.config.main import XiuConfig
from ....infrastructure.config.game_catalog import jsondata
from nonebot.params import CommandArg
from ....core.number_format import number_to
from ....adapters.nonebot.player_checks import check_user
from ....adapters.nonebot.player_checks import get_player_attributes
from ....adapters.nonebot.message_helpers import send_msg_handler
from ....adapters.nonebot.player_checks import check_user_type
from ....infrastructure.messaging.text_image import get_msg_pic
from ....adapters.nonebot.message_helpers import handle_send
from ....infrastructure.observability.player_logs import log_message
from ...info.statistics_service import update_statistics_value
from ....adapters.nonebot.message_helpers import send_help_message
from ....adapters.nonebot.player_checks import update_last_check_info_time
from ...map.spirit_vein import apply_spirit_vein_exp_bonus as _apply_spirit_vein_exp_bonus
from ...tasks.task_data import record_task_progress
from ....adapters.nonebot.cooldown import assign_bot, Cooldown
from ...work.presentation.work_commands import count
from ...impart_pk.impart_pk_uitls import impart_pk_check
from ...impart_pk.presentation.xu_world import xu_world
from ...impart_pk.presentation.impart_pk import impart_pk
from ...boss.boss_limit import boss_limit, DAILY_BATTLE_COUNT
from ...sect.presentation.sect_commands import get_user_sect_task
from ...sect.sectconfig import get_config
from ...rift.presentation.rift_commands import GLOBAL_RIFT_KEY, group_rift
from ...rift.jsondata import read_rift_data
from ...training.training_limit import training_limit
from ...illusion.presentation.IllusionData import IllusionData
from ...dungeon.presentation.dungeon_commands import dungeon_manager
from .two_exp_cd import two_exp_cd
from ..combat_status import build_combat_status, format_combat_status
from ..daily_status import build_daily_status, format_daily_message
from ..exp_summary import build_exp_summary, format_exp_summary
from ..transaction_service import BlessedSpotService
from ..transaction_service import ClosingSettlementService
from ..transaction_service import StoneTrainingSettlementService
from .partner import (  # noqa: F401
    get_mentor_team_attack_buffs,
    load_mentor,
    load_partner,
    load_player_user,
    trigger_mentor_breakthrough_reward,
    trigger_partner_exp_share,
    two_exp_cd_up,
    two_exp_limit,
    use_two_exp_token,
)

cache_help = {}
_sql_message_instance = None
xiuxian_impart = XIUXIAN_IMPART_BUFF()
_blessed_spot_service_instance = None
_closing_settlement_service_instance = None
_stone_training_settlement_service_instance = None
buff_application = BuffApplication(get_paths().game_db, get_paths().player_db)
player_economy_application = PlayerEconomyApplication(get_paths().game_db)
player_state_application = PlayerStateApplication(get_paths().player_db)
runtime_clock = SystemClock()
runtime_random = SystemRandom()
runtime_ids = UUIDGenerator()


def configure_buff_application(application: BuffApplication) -> None:
    global buff_application
    buff_application = application


def _sql_message():
    global _sql_message_instance
    if _sql_message_instance is None:
        _sql_message_instance = XiuxianDateManage()
    return _sql_message_instance


def _initialize_player_state(user_id: str, profile=None):
    # Compatibility fallback remains available as _sql_message().update_user_hp(user_id).
    result = player_state_application.initialize_if_empty(
        user_id,
        fallback=lambda value: _sql_message().update_user_hp(value),
    )
    if profile is not None and result.hp is not None:
        profile["hp"], profile["mp"], profile["atk"] = result.hp, result.mp, result.atk
    return result


def _blessed_spot_service():
    global _blessed_spot_service_instance
    if _blessed_spot_service_instance is None:
        _blessed_spot_service_instance = BlessedSpotService(
            get_paths().game_db, get_paths().player_db
        )
    return _blessed_spot_service_instance


def _closing_settlement_service():
    global _closing_settlement_service_instance
    if _closing_settlement_service_instance is None:
        _closing_settlement_service_instance = ClosingSettlementService(
            get_paths().game_db
        )
    return _closing_settlement_service_instance


def _stone_training_settlement_service():
    global _stone_training_settlement_service_instance
    if _stone_training_settlement_service_instance is None:
        _stone_training_settlement_service_instance = StoneTrainingSettlementService(
            get_paths().game_db, get_paths().player_db
        )
    return _stone_training_settlement_service_instance

def _blessed_spot_operation_id(event, action, user_id):
    event_id = str(
        getattr(event, "message_id", "") or getattr(event, "id", "") or ""
    ).strip()
    if event_id:
        return f"blessed-spot:{event_id}:{action}:{user_id}"
    return f"blessed-spot:{action}:{user_id}:{runtime_ids.new_id()}"


def _closing_enter_operation_id(event, user_id):
    """Build a stable id for one inbound ``闭关`` command."""
    event_id = str(
        getattr(event, "message_id", "") or getattr(event, "id", "") or ""
    ).strip()
    if event_id:
        return f"buff-closing-enter:{event_id}:{user_id}"
    return f"buff-closing-enter:{user_id}:{runtime_ids.new_id()}"


def _closing_settlement_operation_id(event, user_id):
    """Build a stable id for ordinary ``出关`` settlement only."""
    event_id = str(
        getattr(event, "message_id", "") or getattr(event, "id", "") or ""
    ).strip()
    if event_id:
        return f"buff-closing-settle:{event_id}:{user_id}"
    return f"buff-closing-settle:{user_id}:{runtime_ids.new_id()}"


def _closing_reward_inputs(user_id, user_mes, user_cd_message):
    """Read the legacy snapshot once before the feature-owned calculation."""
    from ...world_events.presentation.world_events_commands import (
        get_spirit_vein_exp_bonus_msg,
        get_spirit_vein_exp_multiplier,
    )
    from ....infrastructure.clock_parsing import (
        elapsed_minutes_from_cd_time,
        normalize_cd_time_token,
    )
    from ....infrastructure.database.number_binding import as_int_like

    level = user_mes["level"]
    current_exp = as_int_like(user_mes["exp"])
    exp_cap = max(
        0,
        int(OtherSet().set_closing_type(level)) * XiuConfig().closing_exp_upper_limit
        - current_exp,
    )
    create_time = normalize_cd_time_token(user_cd_message.get("create_time"))
    exp_time = elapsed_minutes_from_cd_time(
        user_cd_message.get("create_time"), on_error=0
    )
    level_rate = _sql_message().get_root_rate(
        user_mes["root_type"], user_id, root_level=user_mes.get("root_level", 0)
    )
    realm_rate = jsondata.level_data()[level]["spend"]
    user_buff_data = UserBuffDate(user_id)
    blessed_rate = user_buff_data.BuffInfo["blessed_spot"] * 0.5
    main = user_buff_data.get_user_main_buff_data() or {}
    return {
        "expected_create_time": create_time,
        "exp_time": exp_time,
        "current_exp": current_exp,
        "current_stone": user_mes.get("stone", 0),
        "current_hp": user_mes.get("hp", 0),
        "current_mp": user_mes.get("mp", 0),
        "exp_cap": exp_cap,
        "closing_exp": XiuConfig().closing_exp,
        "level_rate": level_rate,
        "realm_rate": realm_rate,
        "main_rate": main.get("ratebuff", 0),
        "closing_rate": main.get("clo_exp", 0),
        "blessed_rate": blessed_rate,
        "spirit_vein_multiplier": get_spirit_vein_exp_multiplier(),
        "spirit_vein_message": get_spirit_vein_exp_bonus_msg(),
    }


def _normal_training_operation_id(event, user_id):
    event_id = str(getattr(event, "message_id", "") or getattr(event, "id", "") or "").strip()
    if event_id:
        return f"training:{event_id}:normal:{user_id}"
    return f"training:normal:{user_id}:{runtime_ids.new_id()}"


def _stone_training_operation_id(event, user_id):
    event_id = str(getattr(event, "message_id", "") or getattr(event, "id", "") or "").strip()
    if event_id:
        return f"training:{event_id}:stone:{user_id}"
    return f"training:stone:{user_id}:{runtime_ids.new_id()}"


async def _settle_overdue_training(bot, event, user_id, pending: dict) -> None:
    """Settle a cultivation whose 60-second flow is gone (e.g. the bot restarted)."""
    iso = runtime_clock.now().isocalendar()
    result = buff_application.training_complete(
        operation_id=str(pending["operation_id"]), user_id=str(user_id),
        task_period=f"{iso.year}-W{iso.week:02d}",
    )
    if not result.ok:
        await handle_send(bot, event, result_failure("修炼结算", result))
        return
    data = result.data or {}
    recovery = ""
    if int(data.get("hp_gain", 0)):
        recovery += f"，回复气血：{number_to(int(data['hp_gain']))}"
    if int(data.get("mp_gain", 0)):
        recovery += f"，回复真元：{number_to(int(data['mp_gain']))}"
    log_message(user_id, f"[修炼] 刷新时补结算，获得修为{number_to(int(data.get('exp_gain', 0)))}")
    await handle_send(
        bot, event, f"修炼结束，增加修为：{number_to(int(data.get('exp_gain', 0)))}{recovery}",
        button_id=XiuConfig().button_id, md_type="buff",
        k1="修炼", v1="修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为",
    )


def _normal_pvp_operation_id(event, user_id, opponent_id):
    event_id = str(getattr(event, "message_id", "") or getattr(event, "id", "") or "").strip()
    if event_id:
        return f"normal-pvp:{event_id}:{user_id}:{opponent_id}"
    return f"normal-pvp:{user_id}:{opponent_id}:{runtime_ids.new_id()}"
BLESSEDSPOTCOST = 3500000 # 洞天福地购买消耗

buffinfo = on_command("我的功法", priority=25, block=True)
out_closing = on_command("出关", aliases={"灵石出关"}, priority=5, block=True)
in_closing = on_command("闭关", priority=5, block=True)
up_exp = on_command("修炼", priority=5, block=True)
reset_exp = on_command("重置修炼状态", priority=5, block=True)
stone_exp = on_command("灵石修炼", aliases={"灵石修仙"}, priority=5, block=True)
training_speed_up = on_command("灵石加速", priority=5, block=True)
mind_state = on_command("我的状态", priority=7, block=True)
my_exp = on_command('我的修为', aliases={'修为'}, priority=10, block=True)
qc = on_command("切磋", priority=6, block=True)
buff_help = on_command("功法帮助", aliases={"灵田帮助", "洞天福地帮助"}, priority=5, block=True)
blessed_spot_creat = on_command("洞天福地购买", priority=10, block=True)
blessed_spot_info = on_command("洞天福地查看", priority=11, block=True)
blessed_spot_rename = on_command("洞天福地改名", priority=7, block=True)
ling_tian_up = on_command("灵田开垦", priority=5, block=True)
del_exp_decimal = on_command("抑制黑暗动乱", priority=9, block=True)
daily_info = on_command("日常", priority=9, block=True)


__buff_help__ = """
**功法帮助**
---
**功法**
- 我的功法
> 查看当前修炼的功法
- 抑制黑暗动乱
> 清除修为浮点数，稳定境界

**洞天福地**
- 洞天福地购买
> 购买专属修炼福地
- 洞天福地查看
> 查看福地状态
- 洞天福地改名+名字
> 为福地命名

**灵田**
- 灵田开垦
> 提升灵田等级，增加药材产量（最高9级）

**切磋**
- 切磋@道友
> 友好比试（不消耗气血）

> 洞天福地可加速修炼；灵田约每23小时可收获。
""".strip()

@buff_help.handle(parameterless=[Cooldown(cd_time=0)])
async def buff_help_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """功法帮助"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    msg = __buff_help__
    await send_help_message(bot, event, msg, k1="功法", v1="我的功法", k2="关系", v2="关系帮助", k3="福地", v3="洞天福地")
    await buff_help.finish()

@blessed_spot_creat.handle(parameterless=[Cooldown(cd_time=0)])
async def blessed_spot_creat_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """洞天福地购买"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await blessed_spot_creat.finish()
    user_id = user_info['user_id']
    default_name = f"{user_info['user_name']}道友的家"
    harvest_time = runtime_clock.now().strftime('%Y-%m-%d %H:%M:%S')
    # 先走 operation，避免已拥有洞天福地时同事件重放被前置拦截。
    outcome = buff_application.open(
        operation_id=_blessed_spot_operation_id(event, "open", user_id),
        user_id=user_id,
        stone_cost=BLESSEDSPOTCOST,
        default_name=default_name,
        harvest_time=harvest_time,
    )
    result = SimpleNamespace(**dict(outcome.data or {})); result.status = (outcome.data or {}).get("status", outcome.code or outcome.status); result.succeeded = outcome.ok

    if result.succeeded and (result.status == "duplicate" or outcome.replayed):
        msg = (
            f"恭喜道友拥有了自己的洞天福地，请收集聚灵旗来提升洞天福地的等级吧~\n"
            f"默认名称为：{result.name}\n"
            f"该购买请求已经处理，无需重复提交。"
        )
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_creat.finish()
    if result.status == "already_owned":
        msg = f"道友已经拥有洞天福地了，请发送洞天福地查看吧~"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_creat.finish()
    if result.status == "stone_insufficient":
        msg = f"道友的灵石不足{BLESSEDSPOTCOST}枚，无法购买洞天福地"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_creat.finish()
    if not result.succeeded:
        msg = result_failure("购买洞天福地", result)
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_creat.finish()
    msg = "恭喜道友拥有了自己的洞天福地，请收集聚灵旗来提升洞天福地的等级吧~\n"
    msg += f"默认名称为：{result.name}"
    await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
    await blessed_spot_creat.finish()


@blessed_spot_info.handle(parameterless=[Cooldown(cd_time=0)])
async def blessed_spot_info_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """洞天福地信息"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await blessed_spot_info.finish()
    user_id = user_info['user_id']
    if int(user_info['blessed_spot_flag']) == 0:
        msg = f"道友还没有洞天福地呢，请发送洞天福地购买来购买吧~"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_info.finish()
    msg = f"\n道友的洞天福地:\n"
    user_buff_data = UserBuffDate(user_id).BuffInfo
    if user_info['blessed_spot_name'] == 0:
        blessed_spot_name = "尚未命名"
    else:
        blessed_spot_name = user_info['blessed_spot_name']
    mix_elixir_info = get_player_info(user_id, "mix_elixir_info")
    msg += f"名字：{blessed_spot_name}\n"
    msg += f"修炼速度：增加{user_buff_data['blessed_spot'] * 0.5 * 100}%\n"
    msg += f"药材速度：增加{mix_elixir_info['药材速度'] * 100}%\n"
    msg += f"灵田数量：{mix_elixir_info['灵田数量']}"
    await handle_send(bot, event, msg, md_type="buff", k1="收取", v1="灵田收取", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
    await blessed_spot_info.finish()


@ling_tian_up.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("灵田开垦")
async def ling_tian_up_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """洞天福地灵田升级"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await ling_tian_up.finish()
    user_id = user_info['user_id']
    if int(user_info['blessed_spot_flag']) == 0:
        msg = f"道友还没有洞天福地呢，请发送洞天福地购买吧~"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await ling_tian_up.finish()
    LINGTIANCONFIG = {
        "1": {
            "level_up_cost": 350_0000
        },
        "2": {
            "level_up_cost": 500_0000
        },
        "3": {
            "level_up_cost": 700_0000
        },
        "4": {
            "level_up_cost": 1000_0000
        },
        "5": {
            "level_up_cost": 1500_0000
        },
        "6": {
            "level_up_cost": 2300_0000
        },
        "7": {
            "level_up_cost": 3000_0000
        },
        "8": {
            "level_up_cost": 4000_0000
        },
        "9": {
            "level_up_cost": 5000_0000
        }
    }
    mix_elixir_info = get_player_info(user_id, "mix_elixir_info")
    now_num = mix_elixir_info['灵田数量']
    if now_num == len(LINGTIANCONFIG) + 1:
        msg = f"道友的灵田已全部开垦完毕，无法继续开垦了！"
    else:
        cost = LINGTIANCONFIG[str(now_num)]['level_up_cost']
        if int(user_info['stone']) < cost:
            msg = f"本次开垦需要灵石：{cost}，道友的灵石不足！"
        else:
            outcome = buff_application.upgrade_field(
                operation_id=_blessed_spot_operation_id(event, "upgrade", user_id),
                user_id=user_id,
                expected_level=now_num,
                stone_cost=cost,
                max_level=len(LINGTIANCONFIG) + 1,
            )
            result = SimpleNamespace(**dict(outcome.data or {})); result.succeeded = outcome.ok

            if outcome.code == "schema_missing":
                msg = "洞天福地数据尚未就绪，请检查启动迁移。"
            elif result.succeeded:
                msg = f"道友成功消耗灵石：{result.stone_cost}，灵田数量+1,目前数量:{result.current_level}"
            else:
                msg = result_failure("灵田开垦", result)
    await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
    await ling_tian_up.finish()


@blessed_spot_rename.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("洞天改名")
async def blessed_spot_rename_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent, args: Message = CommandArg()):
    """洞天福地改名"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await blessed_spot_rename.finish()
    user_id = user_info['user_id']
    if int(user_info['blessed_spot_flag']) == 0:
        msg = f"道友还没有洞天福地呢，请发送洞天福地购买吧~"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
        await blessed_spot_rename.finish()
    arg = args.extract_plain_text().strip()
    arg = str(arg)
    if arg == "":
        msg = "请输入洞天福地的名字！"
        await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="改名", v2="洞天福地改名", k3="开垦", v3="灵田开垦")
        await blessed_spot_rename.finish()
    if len(arg) > 9:
        msg = f"洞天福地的名字不可大于9位,请重新命名"
    else:
        outcome = buff_application.rename(
            operation_id=_blessed_spot_operation_id(event, "rename", user_id),
            user_id=user_id,
            expected_name=str(user_info.get("blessed_spot_name", "") or ""),
            new_name=arg,
        )
        result = SimpleNamespace(**dict(outcome.data or {})); result.status = (outcome.data or {}).get("status", outcome.code or outcome.status); result.succeeded = outcome.ok

        if outcome.code == "schema_missing":
            msg = "洞天福地数据尚未就绪，请检查启动迁移。"
        elif result.status == "duplicate":
            msg = f"道友的洞天福地成功改名为：{result.name}\n该改名请求已经处理，无需重复提交。"
        elif result.succeeded:
            msg = f"道友的洞天福地成功改名为：{result.name}"
        else:
            msg = result_failure("洞天改名", result)
    await handle_send(bot, event, msg, md_type="buff", k1="查看", v1="洞天福地查看", k2="购买", v2="洞天福地购买", k3="开垦", v3="灵田开垦")
    await blessed_spot_rename.finish()


@qc.handle(parameterless=[Cooldown(cd_time=60)])
@guard_command("切磋")
async def qc_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent, args: Message = CommandArg()):
    """切磋"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await qc.finish()
    user_id = user_info['user_id']

    give_qq = get_at_user_id(args)  # 艾特的时候存到这里
    give_info = None
    if give_qq:
        if give_qq == str(user_id):
            msg = "道友不会左右互搏之术！"
            await handle_send(bot, event, msg, md_type="buff", k1="切磋", v1="切磋", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
            await qc.finish()
    else:
        arg = args.extract_plain_text().strip()
        give_info = _sql_message().get_user_info_with_name(str(arg))
        give_qq = give_info['user_id'] if give_info else None

    # Raw profile rows seed CAS values; dynamic attributes are only an availability check.
    base1 = dict(user_info)
    base2 = give_info if give_info is not None else (
        _sql_message().get_user_info_with_id(give_qq) if give_qq else None
    )
    user1 = get_player_attributes(user_id)
    user2 = get_player_attributes(give_qq) if give_qq else None

    if base1 and (base1['hp'] is None or base1['hp'] == 0):
        _initialize_player_state(user_id, base1)
        base1 = _sql_message().get_user_info_with_id(user_id)
        user1 = get_player_attributes(user_id)

    if not base1 or not base2 or not user1 or not user2:
        msg = "修仙界没有对方的信息，快邀请对方加入修仙界吧！"
        await handle_send(bot, event, msg, md_type="buff", k1="切磋", v1="切磋", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
        await qc.finish()

    operation_id = _normal_pvp_operation_id(event, base1['user_id'], base2['user_id'])
    replay_data = buff_application.pvp_replay(
        operation_id=operation_id,
        challenger_id=base1['user_id'],
        opponent_id=base2['user_id'],
    )
    if replay_data is not None:
        if replay_data.get("status") == "duplicate":
            await send_msg_handler(bot, event, replay_data.get("battle_messages", []))
            msg = f"获胜的是{replay_data.get('winner_name')}" if replay_data.get("winner_id") else "没有人获胜"
            msg += "\n该切磋请求已经处理，无需重复提交。"
        else:
            msg = "本次切磋请求与已结算记录不一致，请重新发起。"
        await handle_send(bot, event, msg, md_type="buff", k1="切磋", v1="切磋", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
        await qc.finish()

    if int(base1['hp']) <= int(base1['exp']) / 10:
        time = leave_harm_time(user_id)
        msg = f"重伤未愈，动弹不得！距离脱离危险还需要{time}分钟！"
        msg += f"请道友进行闭关，或者使用药品恢复气血，不要干等，没有自动回血！！！"
        await handle_send(bot, event, msg, md_type="buff", k1="切磋", v1="切磋", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
        await qc.finish()

    result, winner_id, winner_name, final = calculate_battle(
        base1['user_id'], base2['user_id'], bot.self_id
    )
    settlement_outcome = buff_application.pvp_settle(
        operation_id=operation_id, user_id=str(base1['user_id']),
        opponent_id=str(base2['user_id']),
        expected_challenger_hp=base1['hp'], expected_challenger_mp=base1['mp'],
        expected_challenger_stamina=base1['user_stamina'], expected_challenger_exp=base1['exp'],
        expected_opponent_hp=base2['hp'], expected_opponent_mp=base2['mp'],
        expected_opponent_stamina=base2['user_stamina'], expected_opponent_exp=base2['exp'],
        challenger_final_hp=final[str(base1['user_id'])][0], challenger_final_mp=final[str(base1['user_id'])][1],
        opponent_final_hp=final[str(base2['user_id'])][0], opponent_final_mp=final[str(base2['user_id'])][1],
        winner_id=winner_id, winner_name=winner_name, battle_messages=result,
    )
    settlement_data = dict(settlement_outcome.data or {})
    settlement = SimpleNamespace(**settlement_data)
    settlement.status = str(
        settlement_data.get("status", settlement_outcome.code or settlement_outcome.status)
    )
    settlement.succeeded = settlement_outcome.ok
    if settlement.succeeded:
        await send_msg_handler(bot, event, settlement.battle_messages)
        msg = f"获胜的是{settlement.winner_name}" if settlement.winner_id else "没有人获胜"
        if settlement.status == "duplicate":
            msg += "\n该切磋请求已经处理，无需重复提交。"
    elif settlement.status == "stamina_insufficient":
        msg = "你没有足够的体力，请等待体力恢复后再试！"
    else:
        msg = result_failure("切磋", settlement, subjects={str(base1["user_id"]):"发起方", str(base2["user_id"]):"应战方"})
    await handle_send(bot, event, msg, md_type="buff", k1="切磋", v1="切磋", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
    await qc.finish()


@reset_exp.handle(parameterless=[Cooldown(cd_time=60)])
async def reset_exp_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """重置修炼状态"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    user_type = 5  # 状态5为修炼
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await reset_exp.finish()
    user_id = user_info['user_id']
    is_type, msg = check_user_type(user_id, user_type)
    if not is_type:
        await handle_send(bot, event, msg, md_type=f"{user_type}", k2="修仙帮助", v2="修仙帮助", k3="秘境帮助", v3="秘境帮助")
        await reset_exp.finish()
    user_cd_message = _sql_message().get_user_cd(user_id) or {}
    reset_create_time = user_cd_message.get("create_time")
    msg = "请等待一分钟生效即可！"
    await handle_send(bot, event, msg)
    await asyncio.sleep(60)
    if _sql_message().clear_user_type_if_match(user_id, user_type, reset_create_time):
        msg = "已重置修炼状态！"
        await handle_send(bot, event, msg, md_type="buff", k1="修炼", v1="修炼", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
    else:
        msg = "修炼状态已是目标状态，无需重复重置。"
        await handle_send(bot, event, msg, md_type="buff", k1="修炼", v1="修炼", k2="状态", v2="我的状态", k3="修为", v3="我的修为")
    await reset_exp.finish()
        
    
# 修炼中再发「修炼」（含点「刷新状态」按钮）只是查看进度，不能被 60 秒冷却拦截。
@up_exp.handle(parameterless=[Cooldown(cd_time=0)])
async def up_exp_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """修炼"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await up_exp.finish()
    user_id = user_info['user_id']
    user_mes = dict(user_info)
    level = user_mes['level']
    use_exp = user_mes['exp']

    max_exp = (
            int(OtherSet().set_closing_type(level)) * XiuConfig().closing_exp_upper_limit
    )  # 获取下个境界需要的修为 * 1.5为闭关上限
    user_get_exp_max = int(max_exp) - use_exp

    if user_get_exp_max < 0:
        # 校验当当前修为超出上限的问题，不可为负数
        user_get_exp_max = 0

    is_type, msg = check_user_type(user_id, 0)
    if not is_type:
        # 修炼进行中：原话术不动，第二行补剩余秒数；「刷新状态」按钮点了继续发送「修炼」。
        pending = buff_application.training_status(user_id=str(user_id))
        if pending is not None:
            now = SystemClock().now()
            try:
                remaining = remaining_seconds(pending, now)
            except (KeyError, ValueError):
                remaining = 0
            # 到点超过宽限仍未结算（如 60 秒流程随重启中断）：刷新时直接补结算，不卡在“还有0秒”。
            if remaining <= 0 and settlement_is_overdue(pending, now):
                await _settle_overdue_training(bot, event, user_id, pending)
                await up_exp.finish()
            await handle_send(
                bot, event, f"{msg}\n还有{remaining}秒", md_type="buff",
                k1="刷新状态", v1="修炼",
                k2="灵石加速", v2="灵石加速",
                send_on_click=("修炼",),
            )
        else:
            await handle_send(bot, event, msg, md_type="0", k2="修仙帮助", v2="修仙帮助", k3="重置修炼", v3="重置修炼状态")

        await up_exp.finish()
    else:
        level_rate = _sql_message().get_root_rate(
            user_mes['root_type'], user_id, root_level=user_mes.get('root_level', 0)
        )
        realm_rate = jsondata.level_data()[level]["spend"]  # 境界倍率
        user_buff_data = UserBuffDate(user_id)
        user_blessed_spot_data = user_buff_data.BuffInfo['blessed_spot'] * 0.5
        mainbuffdata = user_buff_data.get_user_main_buff_data()
        mainbuffratebuff = mainbuffdata['ratebuff'] if mainbuffdata != None else 0  # 功法修炼倍率
        mainbuffcloexp = mainbuffdata['clo_exp'] if mainbuffdata != None else 0  # 功法闭关经验
        mainbuffclors = mainbuffdata['clo_rs'] if mainbuffdata != None else 0  # 功法闭关回复
        
        exp = int(
            XiuConfig().closing_exp * ((level_rate * realm_rate * (1 + mainbuffratebuff) * (1 + mainbuffcloexp) * (1 + user_blessed_spot_data)))
            # 洞天福地为加法
        )  # 本次闭关获取的修为
        exp_rate = runtime_random.uniform(0.9, 1.3)
        exp = int(exp * exp_rate)
        operation_id = _normal_training_operation_id(event, user_id)
        if user_info['root_type'] == '伪灵根':
            give_stone_num = int(runtime_random.randint(10000, 300000) * exp_rate)
            start_result = buff_application.training_start(
                operation_id=operation_id, user_id=str(user_id), kind="mining",
                expected_exp=use_exp, expected_stone=int(user_mes['stone']), reward=give_stone_num,
                exp_cap=max_exp, power_multiplier=level_rate * realm_rate,
            )
            if not start_result.ok:
                await handle_send(bot, event, result_failure("挖矿", start_result))
                await up_exp.finish()
            msg = f"开始挖矿⛏️！【{user_info['user_name']}开始挖矿】\n挥起玄铁镐砸向发光岩壁\n碎石里蹦出带灵气的矿石\n预计时间：60秒"
            await handle_send(bot, event, msg)
            await asyncio.sleep(60)
            iso = runtime_clock.now().isocalendar()
            result = buff_application.training_complete(
                operation_id=operation_id, user_id=str(user_id), task_period=f"{iso.year}-W{iso.week:02d}"
            )
            if not result.ok:
                await handle_send(bot, event, result_failure("挖矿结算", result))
                await up_exp.finish()
            stone_gain = int((result.data or {}).get("stone_gain", 0))
            msg = f"挖矿结束，增加灵石：{stone_gain}"
            log_message(user_id, f"[凡人挖矿] 获得灵石{number_to(stone_gain)}")
            await handle_send(bot, event, msg, button_id=XiuConfig().button_id, md_type="buff", k1="修炼", v1="修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
            await up_exp.finish()
        else:
            exp, spirit_vein_msg = _apply_spirit_vein_exp_bonus(exp, user_get_exp_max)
            start_result = buff_application.training_start(
                operation_id=operation_id, user_id=str(user_id), kind="cultivation",
                expected_exp=use_exp, expected_stone=int(user_mes['stone']), reward=exp,
                exp_cap=max_exp, power_multiplier=level_rate * realm_rate,
            )
            if not start_result.ok:
                await handle_send(bot, event, result_failure("修炼", start_result))
                await up_exp.finish()
            expected_gain = min(exp, max(0, user_get_exp_max))
            msg = f"【{user_info['user_name']}开始修炼】\n盘膝而坐，五心朝天，闭目凝神，渐入空明之境...\n周身灵气如涓涓细流汇聚，在经脉中缓缓流转\n丹田内真元涌动，与天地灵气相互呼应\n渐入佳境，物我两忘，进入深度修炼状态\n预计修炼时间：60秒\n"
        # 不传 button_id：模板按钮会覆盖这里传入的按钮。
        # QQ 客户端一条消息只把第一个“回车指令”链接渲染成按钮，后面的会露出原始
            # mqqapi 地址。所以只让「刷新状态」点击即发送，「灵石加速」照旧填入输入框。
            await handle_send(
                bot, event, msg, md_type="buff",
                k1="刷新状态", v1="修炼", k2="灵石加速", v2="灵石加速",
                send_on_click=("修炼",),
            )
        await asyncio.sleep(60)
        iso = runtime_clock.now().isocalendar()
        result = buff_application.training_complete(
            operation_id=operation_id, user_id=str(user_id),
            task_period=f"{iso.year}-W{iso.week:02d}",
        )
        if not result.ok:
            await handle_send(bot, event, result_failure("修炼结算", result))
            await up_exp.finish()
        result_data = result.data or {}
        exp_gain = int(result_data.get("exp_gain", 0))
        hp_gain = int(result_data.get("hp_gain", 0))
        mp_gain = int(result_data.get("mp_gain", 0))
        recovery_msg = ""
        if hp_gain:
            recovery_msg += f",回复气血：{number_to(hp_gain)}"
        if mp_gain:
            recovery_msg += f",回复真元：{number_to(mp_gain)}"
        paid = int(result_data.get("stone_cost", 0))
        if paid:
            # 灵石加速已把这次修炼结算掉。它的成功回执已送达时这里静默，不再发第二条；
            # 回执没送达（重试后仍失败）时，由这里把结果告诉玩家。
            if operation_id in _speed_up_delivered:
                _speed_up_delivered.pop(operation_id, None)
                log_message(user_id, f"[修炼] 已由灵石加速结算，获得修为{number_to(exp_gain)}，消耗灵石{number_to(paid)}")
                await up_exp.finish()
                return
            msg = f"本次修炼已通过灵石加速完成，增加修为：{number_to(exp_gain)}{recovery_msg}，消耗灵石：{number_to(paid)}"
            log_message(user_id, f"[修炼] 已由灵石加速结算，获得修为{number_to(exp_gain)}，消耗灵石{number_to(paid)}")
            await handle_send(bot, event, msg, button_id=XiuConfig().button_id, md_type="buff", k1="修炼", v1="修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
            await up_exp.finish()
            return
        capped = exp_gain >= user_get_exp_max
        prefix = "修炼结束，本次修炼到达上限，共增加修为：" if capped else "修炼结束，增加修为："
        msg = f"{prefix}{number_to(exp_gain)}{recovery_msg}{spirit_vein_msg}"
        log_message(user_id, f"[修炼] 修炼60秒，获得修为{number_to(exp_gain)}")
        await handle_send(bot, event, msg, button_id=XiuConfig().button_id, md_type="buff", k1="修炼", v1="修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
        await up_exp.finish()

 
@training_speed_up.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("灵石加速")
async def training_speed_up_(bot, event):
    """立即结算进行中的修炼，按实际获得的修为换算消耗灵石（10灵石=1修为）。"""
    user_id = str(event.get_user_id())
    isUser, _user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        return
    settled_operation_id = ""
    try:
        pending = buff_application.training_status(user_id=user_id)
        settled_operation_id = str((pending or {}).get("operation_id") or "")
    except Exception:  # 只用于把回执和原修炼对上；查不到就按未送达处理，由原修炼指令确认
        logger.exception("灵石加速：读取进行中的修炼失败 user_id={}", user_id)
        settled_operation_id = ""
    result = buff_application.training_speed_up(
        operation_id=_normal_training_operation_id(event, user_id), user_id=user_id,
    )
    if not result.ok:
        # 没在修炼、已无可获修为、灵石不足等，都带着状态码回到这里。
        await handle_send(bot, event, result_failure("灵石加速", result, messages={
            "not_in_training": "当前没有进行中的修炼，无法加速。",
            "nothing_to_gain": "本次修炼已无可获得的修为，无需加速。",
            "stone_insufficient": "灵石不足，无法加速（10灵石=1修为）。",
            "speed_up_unsupported": "灵石加速仅在默认仓储下可用。",
        }))
        return
    data = result.data or {}
    exp_gain = int(data.get("exp_gain", 0))
    paid = int(data.get("stone_cost", 0))
    recovery = ""
    if int(data.get("hp_gain", 0)):
        recovery += f"，回复气血：{number_to(int(data['hp_gain']))}"
    if int(data.get("mp_gain", 0)):
        recovery += f"，回复真元：{number_to(int(data['mp_gain']))}"
    log_message(user_id, f"[修炼] 灵石加速结算，获得修为{number_to(exp_gain)}，消耗灵石{number_to(paid)}")
    # 结算已经提交，这条回执必须送到：失败就重试，全部失败才向上抛。
    # 送达后记下这次修炼，原「修炼」指令 60 秒后醒来就不再重复发确认；
    # 没送达则不记，由它醒来时把结果告诉玩家。
    delivered = await _send_speed_up_receipt(
        bot, event,
        f"灵石加速成功！本次修炼立即完成，增加修为：{number_to(exp_gain)}{recovery}，消耗灵石：{number_to(paid)}",
    )
    if delivered and settled_operation_id:
        _speed_up_delivered[settled_operation_id] = None
        while len(_speed_up_delivered) > _SPEED_UP_DELIVERED_LIMIT:
            _speed_up_delivered.pop(next(iter(_speed_up_delivered)))


# 灵石加速成功回执已送达的修炼 operation_id（有序，进程内）。
_speed_up_delivered: dict[str, None] = {}
_SPEED_UP_DELIVERED_LIMIT = 5000
_SPEED_UP_RECEIPT_RETRIES = (0, 1, 2)


async def _send_speed_up_receipt(bot, event, text: str) -> bool:
    """把加速结果送到玩家手里，返回是否送达。

    - 先走常规入口（原生 Markdown 失败会自动降成纯文本），按 0/1/2 秒重试；
    - 仍失败则不带任何按钮和样式，用最底层的 bot.send 再发一次；
    - 全部失败向上抛（NoneBot 记录错误，不静默）。
    """
    for attempt in range(len(_SPEED_UP_RECEIPT_RETRIES)):
        if attempt:
            await asyncio.sleep(_SPEED_UP_RECEIPT_RETRIES[attempt])
        try:
            await handle_send(
                bot, event, text,
                button_id=XiuConfig().button_id, md_type="buff",
                k1="修炼", v1="修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为",
            )
            return True
        except Exception:
            logger.exception("灵石加速回执发送失败（第{}次）user_id={}", attempt + 1, str(event.get_user_id()))
    # 按钮和样式都可能是失败原因：最后只发纯文本。
    await bot.send(event, text)
    return True


@stone_exp.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("灵石修炼")
async def stone_exp_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent, args: Message = CommandArg()):
    """灵石修炼"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await stone_exp.finish()
    user_id = user_info['user_id']
    user_mes = user_info
    level = user_mes['level']
    use_exp = user_mes['exp']
    use_stone = user_mes['stone']
    max_exp = (
            int(OtherSet().set_closing_type(level)) * XiuConfig().closing_exp_upper_limit
    )  # 获取下个境界需要的修为 * 1.5为闭关上限
    user_get_exp_max = int(max_exp) - use_exp

    if user_get_exp_max < 0:
        # 校验当当前修为超出上限的问题，不可为负数
        user_get_exp_max = 0

    msg = args.extract_plain_text().strip()
    stone_num = re.findall(r"\d+", msg)  # 灵石数

    if stone_num:
        pass
    else:
        msg = "请输入正确的灵石数量！"
        await handle_send(bot, event, msg, md_type="buff", k1="灵石修炼", v1="灵石修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
        await stone_exp.finish()
    stone_num = int(stone_num[0])
    # 先 settle：成功后灵石减少，前置“灵石不足”会挡住同事件重放。
    level_rate = _sql_message().get_root_rate(
        user_mes['root_type'], user_id, root_level=user_mes.get('root_level', 0)
    )
    realm_rate = jsondata.level_data()[level]["spend"]
    stone_op_id = _stone_training_operation_id(event, user_id)
    outcome = buff_application.stone_training(
        operation_id=stone_op_id, user_id=str(user_id),
        requested_stone=stone_num, expected_exp=use_exp, expected_stone=use_stone,
        exp_cap=max_exp, power_multiplier=level_rate * realm_rate,
    )
    result = SimpleNamespace(**dict(outcome.data or {}))
    result.status = (outcome.data or {}).get("status", outcome.code or outcome.status)
    result.succeeded = outcome.ok
    if result.succeeded and (result.status == "duplicate" or outcome.replayed):
        msg = f"修炼结束，共增加修为：{result.exp_gain},消耗灵石：{result.stone_cost}\n该修炼请求已经处理，无需重复提交。"
    elif result.status == "stone_insufficient":
        msg = "你的灵石还不够呢，快去赚点灵石吧！"
    elif result.status == "exp_capped":
        msg = "当前修为已到达上限，无法继续灵石修炼！"
    elif not result.succeeded:
        msg = result_failure("灵石修炼", result)
    else:
        capped = result.exp_gain >= user_get_exp_max
        prefix = "修炼结束，本次修炼到达上限" if capped else "修炼结束"
        msg = f"{prefix}，共增加修为：{result.exp_gain},消耗灵石：{result.stone_cost}"
        log_message(user_id, f"[灵石修炼] 消耗灵石{number_to(result.stone_cost)}，获得修为{number_to(result.exp_gain)}")
    await handle_send(bot, event, msg, md_type="buff", k1="灵石修炼", v1="灵石修炼", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
    await stone_exp.finish()


@in_closing.handle(parameterless=[Cooldown(cd_time=0)])
async def in_closing_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """闭关"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await in_closing.finish()
    user_id = user_info['user_id']

    # The application owns the type/root checks and the game/player transaction;
    # keep this adapter limited to operation identity and reply rendering.
    result = buff_application.closing_enter(
        operation_id=_closing_enter_operation_id(event, user_id),
        user_id=str(user_id),
        started_at=runtime_clock.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
    )
    result_data = result.data if isinstance(result.data, dict) else {}
    result_status = str(result_data.get("status") or result.code or result.status)

    if result_status == "ineligible":
        msg = "凡人无法闭关！"
        await handle_send(bot, event, msg, md_type="buff", k1="重入仙途", v1="重入仙途", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
        await in_closing.finish()
    if result.ok and (result_status == "duplicate" or result.replayed):
        msg = "进入闭关状态，如需出关，发送【出关】！\n该闭关请求已经处理，无需重复提交。"
        await handle_send(bot, event, msg, md_type="buff", k1="出关", v1="出关", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
        await in_closing.finish()
    if result.ok:
        msg = "进入闭关状态，如需出关，发送【出关】！"
        log_message(user_id, "[闭关] 进入闭关状态")
        await handle_send(bot, event, msg, md_type="buff", k1="出关", v1="出关", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
        await in_closing.finish()

    msg = result.message or "当前状态无法进入闭关。"
    await handle_send(bot, event, msg, md_type="0", k2="修仙帮助", v2="修仙帮助", k3="闭关", v3="闭关")
    await in_closing.finish()
@out_closing.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("闭关结算")
async def out_closing_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """结算闭关收益、恢复和灵石消耗。"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await out_closing.finish()
    user_id = user_info["user_id"]
    closing_operation_id = _closing_settlement_operation_id(event, user_id)
    try:
        previous = buff_application.closing_replay(closing_operation_id)
    except Exception as exc:
        await handle_send(bot, event, report_exception("查询出关回执", exc))
        await out_closing.finish()
    if previous is not None:
        if previous.ok:
            data = previous.data if isinstance(previous.data, dict) else {}
            replay_message = (
                f"出关结算已完成：修为+{number_to(data.get('exp_gain', 0))}\n"
                "该出关请求已经处理，无需重复提交。"
            )
            if previous.message:
                replay_message += f"\n{previous.message}"
        else:
            replay_message = result_failure("出关回执", previous)
        await handle_send(
            bot,
            event,
            replay_message,
            md_type="buff",
            k1="闭关",
            v1="闭关",
            k2="存档",
            v2="我的修仙信息",
            k3="修为",
            v3="我的修为",
        )
        await out_closing.finish()
    user_mes = dict(user_info)
    user_cd_message = _sql_message().get_user_cd(user_id)
    is_type, msg = check_user_type(user_id, 1)
    if not is_type or not user_cd_message:
        await handle_send(bot, event, msg, md_type="1", k2="修仙帮助", v2="修仙帮助", k3="闭关", v3="闭关")
        await out_closing.finish()

    snapshot = _closing_reward_inputs(user_id, user_mes, user_cd_message)
    expected_create_time = snapshot.pop("expected_create_time")
    reward = buff_application.calculate_closing_reward(
        **snapshot,
        stone_exit=str(event.message) == "灵石出关",
    )
    try:
        result = buff_application.closing_settle(
            operation_id=closing_operation_id, user_id=str(user_id),
            expected_create_time=expected_create_time,
            exp_gain=reward.exp_gain,
            stone_cost=reward.stone_cost,
            new_hp=reward.new_hp,
            new_mp=reward.new_mp,
            new_atk=reward.new_atk,
            new_power=reward.new_power,
            exp_time=reward.exp_time,
        )
    except Exception as exc:
        await handle_send(bot, event, report_exception("出关结算", exc))
        await out_closing.finish()
    if not result.ok:
        await handle_send(bot, event, result_failure("出关结算", result))
        await out_closing.finish()

    hp_msg = (
        ",气血已回满！"
        if reward.new_hp >= int(reward.new_exp / 2)
        else f",回复气血：{number_to(reward.hp_gain)}"
    )
    mp_msg = (
        ",真元已回满！"
        if reward.new_mp >= reward.new_exp
        else f",回复真元：{number_to(reward.mp_gain)}"
    )
    efficiency = f"{int(reward.efficiency * 100)}%"
    if reward.reached_limit:
        msg = f"闭关结束，本次闭关到达上限，共增加修为：{number_to(reward.exp_gain)}{hp_msg}{mp_msg}{reward.spirit_vein_message}"
    else:
        cost_msg = f"，消耗灵石{reward.stone_cost}枚" if reward.stone_cost else ""
        msg = f"闭关结束，共闭关{reward.exp_time}分钟，本次闭关增加修为：{number_to(reward.exp_gain)}(修炼效率：{efficiency}){cost_msg}{hp_msg}{mp_msg}{reward.spirit_vein_message}"
    if result.message:
        msg += f"\n{result.message}"
    await handle_send(bot, event, msg, md_type="buff", k1="闭关", v1="闭关", k2="存档", v2="我的修仙信息", k3="修为", v3="我的修为")
    await out_closing.finish()


@mind_state.handle(parameterless=[Cooldown(cd_time=0)])
async def mind_state_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """我的状态信息"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_msg, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await mind_state.finish()

    user_id = user_msg['user_id']
    update_last_check_info_time(user_id)

    user_info = user_msg
    current_status = load_player_user(user_id)

    user_buff_data = UserBuffDate(user_id)
    base_attr = get_base_attributes(user_id, user_info=user_info)
    final_attr = get_player_attributes(
        user_id,
        base_provider=lambda _user_id: base_attr,
        buff_data_provider=user_buff_data,
    )

    if not base_attr or not final_attr:
        msg = "属性读取失败，请稍后再试。"
        await handle_send(bot, event, msg)
        await mind_state.finish()

    # The checked profile and final projection already contain every field this
    # status view displays; avoid rebuilding the full dynamic player object.
    player_data = {
        "道号": user_info["user_name"],
        "气血": final_attr["current_hp"],
        "真元": final_attr["current_mp"],
    }

    status = build_combat_status(
        user_info,
        player_data=player_data,
        final_attr=final_attr,
        buff_data=user_buff_data,
        dual_status=current_status,
        root_rate=_sql_message().get_root_rate(
            user_info['root_type'], user_id, root_level=user_info.get('root_level', 0)
        ),
        levels=OtherSet().level,
        level_power=_sql_message().get_level_power,
        level_data=jsondata.level_data,
        level_rate_data=jsondata.level_rate_data,
    )
    msg = format_combat_status(status)

    await handle_send(bot, event, msg, md_type="0", k2="修仙帮助", v2="修仙帮助", k3="修为", v3="我的修为")
    await mind_state.finish()

@my_exp.handle(parameterless=[Cooldown(cd_time=10)])
async def my_exp_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """我的修为（群聊/私聊；高境界修为走 as_int_like 避免科学计数/超大数炸）"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await my_exp.finish()

    try:
        user_id = user_info['user_id']
        user_buff_data = UserBuffDate(user_id)
        summary = build_exp_summary(
            user_info,
            buff_data=user_buff_data,
            root_rate=_sql_message().get_root_rate(
                user_info['root_type'], user_id, root_level=user_info.get('root_level', 0)
            ),
            levels=OtherSet().level,
            level_power=_sql_message().get_level_power,
            closing_exp=XiuConfig().closing_exp,
            level_data=jsondata.level_data,
            level_rate_data=jsondata.level_rate_data,
        )
        msg = format_exp_summary(summary)
    except Exception:
        logger.exception("我的修为查询失败 user_id={}", user_info.get("user_id"))
        msg = "修为信息读取失败：查询过程异常。"

    await handle_send(
        bot, event, msg,
        md_type="buff",
        k1="突破", v1="突破",
        k2="存档", v2="我的修仙信息",
        k3="状态", v3="我的状态",
    )
    await my_exp.finish()

@buffinfo.handle(parameterless=[Cooldown(cd_time=0)])
async def buffinfo_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """我的功法"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await buffinfo.finish()

    user_id = user_info['user_id']
    buff_reader = UserBuffDate(user_id)
    buff_info = buff_reader.BuffInfo
    mainbuffdata = buff_reader.get_user_main_buff_data()
    if mainbuffdata != None:
        s, mainbuffmsg = get_main_info_msg(str(buff_info['main_buff']))
    else:
        mainbuffmsg = ''
        
    subbuffdata = buff_reader.get_user_sub_buff_data()#辅修功法13
    if subbuffdata != None:
        sub, subbuffmsg = get_sub_info_msg(str(buff_info['sub_buff']))
    else:
        subbuffmsg = ''
        
    effect1buffdata = buff_reader.get_user_effect1_buff_data()
    if effect1buffdata != None:
        effect1, effect1buffmsg = get_effect_info_msg(str(buff_info['effect1_buff']))
    else:
        effect1buffmsg = ''
        
    effect2buffdata = buff_reader.get_user_effect2_buff_data()
    if effect2buffdata != None:
        effect2, effect2buffmsg = get_effect_info_msg(str(buff_info['effect2_buff']))
    else:
        effect2buffmsg = ''
        
    secbuffdata = buff_reader.get_user_sec_buff_data()
    secbuffmsg = get_sec_msg(secbuffdata) if get_sec_msg(secbuffdata) != '无' else ''
    msg = f"""
**我的功法**
---
主功法：{mainbuffdata["name"] if mainbuffdata != None else '无'}
> {mainbuffmsg}

辅修功法：{subbuffdata["name"] if subbuffdata != None else '无'}
> {subbuffmsg}

神通：{secbuffdata["name"] if secbuffdata != None else '无'}
> {secbuffmsg}

身法：{effect1buffdata["name"] if effect1buffdata != None else '无'}
> {effect1buffmsg}

瞳术：{effect2buffdata["name"] if effect2buffdata != None else '无'}
> {effect2buffmsg}
"""

    await handle_send(bot, event, msg, md_type="buff", k1="日常", v1="日常", k2="修为", v2="我的修为", k3="背包", v3="我的背包", k4="帮助", v4="修仙帮助")
    await buffinfo.finish()


@del_exp_decimal.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("抑制黑暗动乱")
async def del_exp_decimal_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """清除修为浮点数"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await del_exp_decimal.finish()
    user_id = user_info['user_id']
    exp = user_info['exp']
    result = player_economy_application.normalize_experience(user_id, exp)
    if result.status == "schema_missing":
        msg = "修为数据尚未就绪，请检查数据库。"
    elif result.status == "user_missing":
        msg = "未找到用户数据，请重新查询后操作。"
    elif result.status == "state_changed":
        msg = result_failure("整理修为", {"status":"exp_changed"})
    elif result.succeeded:
        msg = "黑暗动乱暂时抑制成功！"
    else:
        msg = result_failure("整理修为", result)
    await handle_send(bot, event, msg)
    await del_exp_decimal.finish()


class _DailyCommandReaders:
    """``日常`` 指令沿用的读取（含原有的幻境建档、副本初始化等写入）。"""

    @property
    def dual_base_limit(self):
        return two_exp_limit

    @property
    def work_limit(self):
        return count

    @property
    def battle_limit(self):
        return DAILY_BATTLE_COUNT

    def now(self):
        return runtime_clock.now()

    def dual_used(self, user_id):
        return two_exp_cd.find_user(user_id)

    def impart_info(self, user_id):
        return xiuxian_impart.get_user_impart_info_with_id(user_id)

    def main_buff(self, user_id):
        return UserBuffDate(user_id).get_user_main_buff_data()

    def mix_elixir_info(self, user_id):
        return get_player_info(user_id, "mix_elixir_info")

    def sect_config(self):
        return get_config()

    def active_sect_task(self, user_id):
        return get_user_sect_task(user_id)

    def work_num(self, user_id):
        return _sql_message().get_work_num(user_id)

    def impart_pk_data(self, user_id):
        return impart_pk.find_user_data(user_id)

    def sect_info(self, sect_id):
        return _sql_message().get_sect_info(sect_id)

    def battle_count(self, user_id):
        return boss_limit.get_battle_count(user_id)

    def current_rift(self):
        try:
            return group_rift[GLOBAL_RIFT_KEY]
        except KeyError:
            return None

    def user_cd(self, user_id):
        return _sql_message().get_user_cd(user_id)

    def rift_info(self, user_id):
        return read_rift_data(user_id)

    def training_info(self, user_id):
        return training_limit.get_user_training_info(user_id)

    def illusion_info(self, user_id):
        return IllusionData.get_or_create_user_illusion_info(user_id)

    def dungeon_status(self, user_id):
        return dungeon_manager.get_player_status(user_id)


_DAILY_COMMAND_READERS = _DailyCommandReaders()


@daily_info.handle(parameterless=[Cooldown(cd_time=0)])
@guard_command("日常")
async def daily_info_(bot: Bot, event: GroupMessageEvent | PrivateMessageEvent):
    """日常信息"""
    bot, send_group_id = await assign_bot(bot=bot, event=event)
    isUser, user_info, msg = check_user(event)
    if not isUser:
        await handle_send(bot, event, msg, md_type="我要修仙")
        await daily_info.finish()
    
    status = build_daily_status(user_info, _DAILY_COMMAND_READERS)
    msg = format_daily_message(status)
    from ...info.status_card import daily_action_buttons, nav_kwargs

    btns = daily_action_buttons(status.button_flags())
    await handle_send(bot, event, msg, **nav_kwargs(md_type="修仙", buttons=btns))
    await daily_info.finish()
