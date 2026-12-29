"""玩家网页端只读读模型（技术方案 7.1 / 7.2）。

- 只调用读方法：不写库、不写文件、不加业务锁、不触发结算（修炼到期也只显示“等待机器人结算”）；
  不调用 ``update_last_check_info_time``、不用 ``initialize_missing=True``、不建幻境 JSON、不初始化副本。
- 计算复用 QQ 指令抽出的纯函数（``build_profile_detail`` / ``build_combat_status`` /
  ``build_exp_summary`` / ``build_daily_status``），读取换成只读读法。
- 大数一律 ``str(int)`` 下发；不下发玩家 ID / openid。
- ``/overview`` 7 个分区各自隔离：分区失败只返回 ``{ok:false, error{code, error_id}}``；
  ``/daily`` 细到单项。其他接口的未知异常向上抛，由玩家端 app 统一转 500 + 定位号。
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime
from typing import Any, Callable

from ...infrastructure.database.number_binding import as_int_like
from ..buff.combat_status import DUAL_STATUS_DISPLAY, build_combat_status
from ..buff.daily_status import build_daily_status
from ..buff.exp_summary import build_exp_summary
from ..info.profile_detail import NO_NAME_TEXT, build_profile_detail
from .application import user_tag
from .guide_commands import (
    CONFIRM_USE_HINT,
    daily_guide_key,
    guides_payload,
    item_name_usable,
    use_item_command,
)
from .rank_reader import PlayerRank, PlayerRankReader
from .reasons import PLAYER_WEB_DATA_UNAVAILABLE

_default_logger = logging.getLogger(__name__)

OVERVIEW_SECTIONS = ("identity", "cultivation", "resources", "current", "combat", "gear", "relations")
DAILY_KIND_ORDER = {"todo": 0, "running": 1, "cd": 2, "done": 3, "fail": 3, "off": 4}
# 同一次读取算出的多项：读取失败时 on_error 只报首项，其余项沿用首项的定位号
_DAILY_SHARED_READER = {"impart_explore": "impart_pk"}
RANK_LIMIT = 50
BACKPACK_PAGE_SIZE = 20
DR_ELIXIR_ID = 1999
DRJD_ELIXIR_ID = 1998

# user_cd.type：0 空闲、1 闭关、2 悬赏、3 秘境、4 虚神界、5 修炼
CD_STATES = {
    0: ("idle", "空闲"),
    1: ("closing", "闭关中"),
    2: ("work", "悬赏令进行中"),
    3: ("rift", "秘境探索中"),
    4: ("impart", "虚神界中"),
    5: ("training", "修炼中"),
}

RANK_BOARDS = {
    "realm": ("realm_top", "境界排行榜"),
    "stone": ("stone_top", "灵石排行榜"),
    "power": ("power_top", "战力排行榜"),
    "sect": ("scale_top", "宗门建设排行榜"),
    "root": ("root_top", "轮回排行榜"),
}

BACKPACK_CATEGORIES = (
    ("all", "全部"),
    ("equip", "装备"),
    ("skill", "功法"),
    ("elixir", "丹药"),
    ("herb", "药材"),
    ("other", "其他"),
)
_CATEGORY_BY_TYPE = {"装备": "equip", "技能": "skill", "丹药": "elixir", "药材": "herb"}
_OTHER_TYPE_ORDER = ("神物", "聚灵旗", "特殊道具", "炼丹炉", "礼包")
# 与 QQ 丹药背包同一分类与顺序（back_commands._build_danyao_sections_for_md）
_ELIXIR_TYPE_ORDER = {
    "hp": 1, "stamina": 2, "all": 3, "level_up_rate": 4,
    "level_up_big": 5, "atk_buff": 6, "exp_up": 7, "level_up": 8, "未知": 999,
}
_ELIXIR_TYPE_NAMES = {
    "hp": "气血回复丹药",
    "stamina": "体力回复丹药",
    "all": "全状态回复丹药",
    "level_up_rate": "突破丹药",
    "level_up_big": "大境界突破丹药",
    "atk_buff": "永久攻击丹药",
    "exp_up": "经验增加丹药",
    "level_up": "突破辅助丹药",
    "未知": "未知类型丹药",
}
# ``使用`` 指令支持的物品类型与数量规则（back_commands.use_）
_USE_WITH_QUANTITY = {"丹药", "神物", "礼包"}
_USE_SINGLE = {"装备", "技能", "聚灵旗"}


class CharacterMissing(Exception):
    """票据有效但角色已不存在（接口返回 401 + ``player_web_character_missing``）。"""


class NotFound(Exception):
    """参数指向的对象不存在（未知榜单、背包中没有的物品；接口返回 404 + ``player_web_not_found``）。"""


def new_error_id() -> str:
    return uuid.uuid4().hex[:12]


def int_str(value: Any) -> str:
    return str(as_int_like(value if value not in (None, "") else 0))


def _epoch(value: Any) -> int | None:
    """``user_cd`` / 修炼记录里的本地无时区时间 → Unix 秒。"""
    from ...infrastructure.clock_parsing import parse_cd_datetime

    if value in (None, "", 0, "0"):
        return None
    parsed = value if isinstance(value, datetime) else parse_cd_datetime(value, default=None)
    if parsed is None:
        return None
    if parsed.tzinfo is not None:
        return int(parsed.timestamp())
    return int(time.mktime(parsed.timetuple()))


def _percent(value: Any) -> str:
    return f"{float(value):.2f}"


class _Memo:
    """同一请求内的共享读取：成功值与异常都只计算一次。"""

    def __init__(self) -> None:
        self._values: dict[str, tuple[bool, Any]] = {}

    def get(self, key: str, factory: Callable[[], Any]) -> Any:
        if key in self._values:
            ok, value = self._values[key]
            if ok:
                return value
            raise value
        try:
            value = factory()
        except Exception as exc:
            self._values[key] = (False, exc)
            raise
        self._values[key] = (True, value)
        return value


class PlayerWebSources:
    """网页端全部读取入口（只读读法）。依赖在调用时导入，模块导入时不加载 QQ 指令模块。"""

    def manager(self):
        from ...infrastructure.database.game_storage import XiuxianDateManage

        return XiuxianDateManage()

    def config(self):
        from ...infrastructure.config.main import XiuConfig

        return XiuConfig()

    def now(self) -> datetime:
        return datetime.now()

    def epoch_now(self) -> int:
        return int(time.time())

    def profile(self, user_id):
        from ...paths import get_paths
        from ..info.profile_application import PlayerProfileApplication

        return PlayerProfileApplication(get_paths().game_db).get_user_profile(str(user_id))

    def buff_data(self, user_id):
        from ...infrastructure.database.game_storage import UserBuffDate

        return UserBuffDate(user_id, initialize_missing=False)

    def impart(self, user_id):
        from ...paths import get_paths
        from ..impart.application import ImpartApplication

        paths = get_paths()
        return ImpartApplication(
            paths.game_db, impart_database=paths.impart_db, player_database=paths.player_db
        ).state(str(user_id), ensure=False)

    def final_attributes(self, user_id, user_info, buff_data):
        from ...infrastructure.database.game_storage import get_base_attributes, peek_user_accessory_data
        from ..info.attribute_application import PlayerAttributeApplication
        from ..tianti.tianti_data import TiantiDataManager

        return PlayerAttributeApplication().get_final_attributes(
            user_id,
            base_provider=lambda _user_id: get_base_attributes(user_id, user_info=user_info),
            buff_data_provider=buff_data,
            impart_provider=self.impart,
            accessory_provider=peek_user_accessory_data,
            tianti_provider=TiantiDataManager().peek_user_tianti_info,
        )

    def root_rate(self, user_id, user_info):
        return self.manager().get_root_rate(
            user_info["root_type"], user_id, root_level=user_info.get("root_level", 0)
        )

    def level_data(self):
        from ...infrastructure.config.game_catalog import jsondata

        return jsondata.level_data()

    def level_rate_data(self):
        from ...infrastructure.config.game_catalog import jsondata

        return jsondata.level_rate_data()

    def levels(self):
        from ..base.cultivation_rules import OtherSet

        return OtherSet().level

    def level_power(self, level):
        return self.manager().get_level_power(level)

    def rank_levels(self):
        from ...infrastructure.config.main import convert_rank

        return convert_rank("江湖好手")[1]

    def date_diff(self, new_time, old_time) -> int:
        from ..base.cultivation_rules import OtherSet

        return OtherSet().date_diff(new_time, old_time)

    def title_name(self, user_id) -> str:
        from ..title.title_data import get_equipped_title_display

        return get_equipped_title_display(str(user_id))

    def sect_name(self, sect_id):
        from ...paths import get_paths
        from ..sect.sect_info_repository import SectInfoSqlRepository

        return SectInfoSqlRepository(get_paths().game_db).get_name_by_id(sect_id)

    def sect_positions(self):
        from ...infrastructure.config.game_catalog import jsondata

        return jsondata.sect_config_data()

    def partner(self, user_id):
        from ..buff.partner_storage import peek_partner

        return peek_partner(user_id)

    def mentor(self, user_id):
        from ..buff.partner_storage import peek_mentor

        return peek_mentor(user_id)

    def apprentice_ids(self, user_id, mentor_data):
        from ..buff.partner_storage import peek_display_apprentice_ids

        return peek_display_apprentice_ids(user_id, mentor_data)

    def user_names(self, user_ids):
        return self.manager().get_user_names_by_ids(list(user_ids))

    def natal(self, user_id):
        from ..natal_treasure.natal_data import NatalTreasure

        return NatalTreasure.read_existing_data(user_id)

    def dual_status(self, user_id) -> str:
        """双修保护状态（只读；``status`` 表不存在按“关闭”）。"""
        from ...infrastructure.database.player_data_manager import peek_player_fields
        from ..buff.transaction_service import PartnerProtectionService

        row = peek_player_fields(str(user_id), "status") or {}
        return PartnerProtectionService.normalize(row.get("two_exp_protect"))

    def user_cd(self, user_id):
        return self.manager().peek_user_cd(str(user_id))

    def training_pending(self, user_id):
        from ...paths import get_paths
        from ..buff.training_complete_repository import NormalTrainingCompleteSqlRepository

        paths = get_paths()
        return NormalTrainingCompleteSqlRepository(paths.game_db, paths.player_db).peek_pending(str(user_id))

    def goods_num(self, user_id, goods_id) -> int:
        return int(self.manager().goods_num(str(user_id), goods_id) or 0)

    def back(self, user_id):
        return self.manager().get_back_msg(str(user_id), compact=True) or []

    def item_info(self, goods_id):
        from ...infrastructure.database.game_storage import items

        try:
            return items.get_data_by_item_id(int(goods_id))
        except Exception:
            return None

    def rank_rows(self, method: str):
        return getattr(self.manager(), method)() or []

    def daily_readers(self):
        from .daily_readers import PLAYER_WEB_DAILY_READERS

        return PLAYER_WEB_DAILY_READERS

    def rank_orders(self):
        from ..back.presentation.back_util import EQUIPMENT_RANK_ORDER, SKILL_RANK_ORDER, YAOCAI_RANK_ORDER

        return EQUIPMENT_RANK_ORDER, SKILL_RANK_ORDER, YAOCAI_RANK_ORDER


class _WebProfileReaders:
    """``build_profile_detail`` 的网页读法：属性取本次请求已算好的结果，其余转到只读来源。"""

    def __init__(self, sources: PlayerWebSources, final_attr: Callable[[], Any], natal: Callable[[], Any]):
        self._sources = sources
        self._final_attr = final_attr
        self._natal = natal

    def final_attributes(self, user_id, user_info, buff_data, impart_provider):
        return self._final_attr()

    def root_rate(self, user_id, user_info):
        return self._sources.root_rate(user_id, user_info)

    def level_data(self):
        return self._sources.level_data()

    def level_rate_data(self):
        return self._sources.level_rate_data()

    def levels(self):
        return self._sources.levels()

    def level_power(self, level):
        return self._sources.level_power(level)

    def sect_name(self, sect_id):
        return self._sources.sect_name(sect_id)

    def sect_positions(self):
        return self._sources.sect_positions()

    def partner(self, user_id):
        return self._sources.partner(user_id)

    def mentor(self, user_id):
        return self._sources.mentor(user_id)

    def apprentice_ids(self, user_id, mentor_data):
        return self._sources.apprentice_ids(user_id, mentor_data)

    def user_names(self, relation_ids, apprentice_ids):
        return self._sources.user_names(list(relation_ids) + list(apprentice_ids))

    def natal(self, user_id):
        return self._natal()


class _PlayerContext:
    """一次请求内某个玩家的共享读取（按需计算、只算一次）。"""

    def __init__(self, sources: PlayerWebSources, user_id: str, user_info: dict) -> None:
        self.sources = sources
        self.user_id = user_id
        self.user_info = user_info
        self._memo = _Memo()

    def buff_data(self):
        return self._memo.get("buff_data", lambda: self.sources.buff_data(self.user_id))

    def final_attr(self):
        def load():
            attr = self.sources.final_attributes(self.user_id, self.user_info, self.buff_data())
            if not attr:
                raise RuntimeError("final attributes unavailable")
            return attr

        return self._memo.get("final_attr", load)

    def root_rate(self):
        return self._memo.get("root_rate", lambda: self.sources.root_rate(self.user_id, self.user_info))

    def levels(self):
        return self._memo.get("levels", self.sources.levels)

    def natal(self):
        return self._memo.get("natal", lambda: self.sources.natal(self.user_id))

    def dual_status(self):
        return self._memo.get("dual_status", lambda: self.sources.dual_status(self.user_id))

    def detail(self):
        def load():
            return build_profile_detail(
                self.user_info,
                buff_data=self.buff_data(),
                rank=(0, 0),
                title_name=self.sources.title_name(self.user_id),
                readers=_WebProfileReaders(self.sources, self.final_attr, self.natal),
            )

        return self._memo.get("detail", load)

    def exp_summary(self):
        def load():
            return build_exp_summary(
                self.user_info,
                buff_data=self.buff_data(),
                root_rate=self.root_rate(),
                levels=self.levels(),
                level_power=self.sources.level_power,
                closing_exp=self.sources.config().closing_exp,
                level_data=self.sources.level_data,
                level_rate_data=self.sources.level_rate_data,
            )

        return self._memo.get("exp_summary", load)

    def combat(self):
        def load():
            final_attr = self.final_attr()
            return build_combat_status(
                self.user_info,
                player_data={
                    "道号": self.user_info["user_name"],
                    "气血": final_attr["current_hp"],
                    "真元": final_attr["current_mp"],
                },
                final_attr=final_attr,
                buff_data=self.buff_data(),
                dual_status=self.dual_status(),
                root_rate=self.root_rate(),
                levels=self.levels(),
                level_power=self.sources.level_power,
                level_data=self.sources.level_data,
                level_rate_data=self.sources.level_rate_data,
            )

        return self._memo.get("combat", load)


def _equipment(data) -> dict | None:
    if not data:
        return None
    return {"name": str(data.get("name", "")), "level": str(data.get("level", ""))}


class PlayerWebReadModels:
    def __init__(
        self,
        sources: PlayerWebSources | None = None,
        *,
        rank_reader: PlayerRankReader | None = None,
        log: Any = None,
    ) -> None:
        self._sources = sources or PlayerWebSources()
        self._rank_reader = rank_reader or PlayerRankReader()
        self._log = log if log is not None else _default_logger

    # -- 公共 ------------------------------------------------------------------

    def _profile(self, user_id) -> dict:
        user_info = self._sources.profile(user_id)
        if not user_info:
            raise CharacterMissing(str(user_id))
        return dict(user_info)

    def _log_failure(self, what: str, user_id, error_id: str) -> None:
        self._log.exception(f"[玩家网页] {what}读取失败 user={user_tag(str(user_id))} 定位号={error_id}")

    def _section(self, name: str, user_id, builder: Callable[[], dict]) -> dict:
        try:
            return {"ok": True, "data": builder()}
        except Exception:
            error_id = new_error_id()
            self._log_failure(f"总览分区 {name} ", user_id, error_id)
            return {"ok": False, "error": {"code": PLAYER_WEB_DATA_UNAVAILABLE, "error_id": error_id}}

    def _rank(self, user_id) -> PlayerRank:
        return self._rank_reader.read(str(user_id))

    def _daily_status(self, user_info: dict, errors: dict[str, str] | None = None):
        def on_error(key, exc):
            error_id = new_error_id()
            if errors is not None:
                errors[key] = error_id
            self._log.error(
                f"[玩家网页] 日常单项读取失败 item={key} user={user_tag(str(user_info['user_id']))} "
                f"定位号={error_id} error={type(exc).__name__}"
            )

        return build_daily_status(
            user_info, self._sources.daily_readers(), isolate_errors=True, on_error=on_error
        )

    # -- /me -------------------------------------------------------------------

    def me(self, user_id, *, expires_in: int) -> dict:
        user_info = self._profile(user_id)
        try:
            daily_todo = self._daily_status(user_info).todo_count
        except Exception:
            self._log_failure("待办数", user_id, new_error_id())
            daily_todo = None
        return {
            "expires_in": int(expires_in),
            "name": user_info.get("user_name") or NO_NAME_TEXT,
            "level": str(user_info.get("level") or ""),
            "daily_todo": daily_todo,
        }

    # -- /overview -------------------------------------------------------------

    def overview(self, user_id) -> dict:
        user_info = self._profile(user_id)
        ctx = _PlayerContext(self._sources, str(user_id), user_info)
        builders = {
            "identity": lambda: self._identity(ctx),
            "cultivation": lambda: self._cultivation(ctx),
            "resources": lambda: self._resources(ctx),
            "current": lambda: self._current(ctx),
            "combat": lambda: self._combat(ctx),
            "gear": lambda: self._gear(ctx),
            "relations": lambda: self._relations(ctx),
        }
        return {
            "sections": {name: self._section(name, user_id, builders[name]) for name in OVERVIEW_SECTIONS},
            "server_now": self._sources.epoch_now(),
        }

    def _identity(self, ctx: _PlayerContext) -> dict:
        detail = ctx.detail()
        return {
            "name": detail.user_name,
            "title": str(detail.title_name or ""),
            "level": detail.level,
            "root": {
                "name": str(detail.root),
                "type": str(detail.root_type),
                "rate_percent": str(detail.root_rate_percent),
            },
            "sect": detail.sect_name,
            "sect_position": detail.sect_position,
            "register_no": int_str(detail.register_no),
        }

    def _cultivation(self, ctx: _PlayerContext) -> dict:
        detail = ctx.detail()
        summary = ctx.exp_summary()
        return {
            "exp": str(summary.exp),
            "cap_exp": str(summary.cap_exp),
            "next_level": summary.next_level,
            "next_need": str(summary.need_exp) if summary.next_level else None,
            "remaining": str(summary.remaining_exp),
            "breakthrough_text": detail.exp_message,
            "breakthrough_rate": str(detail.breakthrough_rate),
            "efficiency_percent": str(summary.efficiency_percent),
            "exp_per_min": str(summary.exp_per_min),
        }

    def _resources(self, ctx: _PlayerContext) -> dict:
        config = self._sources.config()
        detail = ctx.detail()
        rank = self._rank(ctx.user_id)
        return {
            "stone": int_str(ctx.user_info.get("stone")),
            "power": str(int(detail.power)),
            "stamina": int_str(ctx.user_info.get("user_stamina")),
            "stamina_max": str(int(config.max_stamina)),
            "stamina_recovery_per_min": str(int(config.stamina_recovery_points)),
            "exp_rank": None if rank.exp_rank is None else str(rank.exp_rank),
            "stone_rank": None if rank.stone_rank is None else str(rank.stone_rank),
            "rank_as_of": rank.as_of,
        }

    def _activity(self, user_id) -> dict:
        """当前状态（``user_cd`` + 修炼待结算），总览与修炼状态页共用。"""
        now = self._sources.epoch_now()
        cd = self._sources.user_cd(user_id) or {}
        try:
            cd_type = int(cd.get("type") or 0)
        except (TypeError, ValueError):
            cd_type = 0
        state, label = CD_STATES.get(cd_type, ("busy", "忙碌中"))
        started_at = _epoch(cd.get("create_time")) if cd_type else None
        settle_at = None
        exp_gain = None
        if cd_type == 5:
            pending = self._sources.training_pending(user_id)
            if pending is not None:
                settle_at = _epoch(pending.get("scheduled_time"))
                exp_gain = int_str(pending.get("exp_gain"))
        return {
            "state": state,
            "label": label,
            "started_at": started_at,
            "settle_at": settle_at,
            "server_now": now,
            "awaiting_settlement": settle_at is not None and settle_at <= now,
            "exp_gain": exp_gain,
        }

    def _current(self, ctx: _PlayerContext) -> dict:
        activity = self._activity(ctx.user_id)
        activity.pop("exp_gain", None)
        return activity

    def _combat(self, ctx: _PlayerContext) -> dict:
        status = ctx.combat()
        return {
            "hp": int_str(status.hp),
            "hp_max": str(int(status.max_hp)),
            "mp": int_str(status.mp),
            "mp_max": str(int(status.max_mp)),
            "atk": str(int(status.attack)),
            "crit_rate": _percent(status.crit_rate),
            "crit_damage": _percent(status.crit_damage),
            "damage_reduction": _percent(status.damage_reduction),
            "crit_resist": _percent(status.crit_resist),
            "crit_damage_reduction": _percent(status.crit_damage_reduction),
            "armor_penetration": _percent(status.armor_penetration),
            "speed": str(int(status.speed)),
            "boss_damage_bonus": _percent(status.boss_damage_bonus),
            "cultivation_efficiency": str(int(status.efficiency_percent)),
            "practice": {
                "atk": {"level": int_str(status.atk_practice), "bonus_percent": int_str(status.atk_practice * 4)},
                "hp": {"level": int_str(status.hp_practice), "bonus_percent": int_str(status.hp_practice * 5)},
                "mp": {"level": int_str(status.mp_practice), "bonus_percent": int_str(status.mp_practice * 5)},
            },
        }

    def _gear(self, ctx: _PlayerContext) -> dict:
        detail = ctx.detail()
        status = ctx.combat()
        buff_data = ctx.buff_data()
        natal = ctx.natal()
        return {
            "main_buff": detail.main_buff_name,
            "sub_buff": detail.sub_buff_name,
            "sec_buff": detail.sec_buff_name,
            "effect1": detail.effect1_buff_name,
            "effect2": detail.effect2_buff_name,
            "weapon": _equipment(buff_data.get_user_weapon_data()),
            "armor": _equipment(buff_data.get_user_armor_buff_data()),
            "natal_treasure": None if natal is None else {
                "name": str(natal.get("name", "未知法宝")),
                "level": int_str(natal.get("level", 0)),
            },
            "accessory_bonus": list(status.accessory_lines),
            "set_bonus": list(status.set_bonus_lines),
        }

    def _relations(self, ctx: _PlayerContext) -> dict:
        detail = ctx.detail()
        return {
            "partner": detail.partner_info,
            "mentor": detail.mentor_info,
            "apprentices": detail.apprentice_info,
            "dual_protection": DUAL_STATUS_DISPLAY.get(ctx.dual_status(), "🔒 关闭"),
        }

    # -- /daily ----------------------------------------------------------------

    def daily(self, user_id) -> dict:
        user_info = self._profile(user_id)
        errors: dict[str, str] = {}
        status = self._daily_status(user_info, errors)
        order = {item.key: index for index, item in enumerate(status.items)}
        items = []
        for item in sorted(status.items, key=lambda it: (DAILY_KIND_ORDER.get(it.kind, 9), order[it.key])):
            entry = {"key": item.key, "label": item.label, "kind": item.kind, "text": item.text}
            if item.kind == "todo":
                guide_key = daily_guide_key(item.key, item.text)
                if guide_key:
                    entry["guide_key"] = guide_key
            error_id = errors.get(item.key) or errors.get(_DAILY_SHARED_READER.get(item.key, ""))
            if error_id and not getattr(item, "ok", True):
                entry["error_id"] = error_id
            items.append(entry)
        return {"items": items, "todo_count": status.todo_count}

    # -- /rank -----------------------------------------------------------------

    def rank(self, user_id, board: str) -> dict:
        board = str(board or "realm")
        if board not in RANK_BOARDS:
            raise NotFound(board)
        user_info = self._profile(user_id)
        method, title = RANK_BOARDS[board]
        own_name = user_info.get("user_name")
        own_sect = user_info.get("sect_id")
        rows = []
        for index, row in enumerate(list(self._sources.rank_rows(method))[:RANK_LIMIT], start=1):
            if board == "sect":
                entry = {"no": index, "name": str(row[1]), "value": int_str(row[2])}
                is_me = bool(own_sect) and str(row[0]) == str(own_sect)
            elif board == "realm":
                entry = {"no": index, "name": str(row[0]), "level": str(row[1]), "value": int_str(row[2])}
                is_me = bool(own_name) and row[0] == own_name
            else:
                entry = {"no": index, "name": str(row[0]), "value": int_str(row[1])}
                is_me = bool(own_name) and row[0] == own_name
            entry["is_me"] = is_me
            rows.append(entry)
        rank = self._rank(user_id)
        return {
            "board": board,
            "title": title,
            "rows": rows,
            "me": {
                "exp_rank": None if rank.exp_rank is None else str(rank.exp_rank),
                "stone_rank": None if rank.stone_rank is None else str(rank.stone_rank),
                "as_of": rank.as_of,
                "on_board": any(entry["is_me"] for entry in rows),
            },
        }

    # -- /training -------------------------------------------------------------

    def training(self, user_id) -> dict:
        self._profile(user_id)
        activity = self._activity(str(user_id))
        if activity["state"] == "idle":
            guide_keys = ["training", "closing"]
        elif activity["state"] == "closing":
            guide_keys = ["closing_out"]
        else:
            guide_keys = []
        return {**activity, "guide_keys": guide_keys}

    # -- /breakthrough ---------------------------------------------------------

    def breakthrough(self, user_id) -> dict:
        user_info = self._profile(user_id)
        ctx = _PlayerContext(self._sources, str(user_id), user_info)
        summary = ctx.exp_summary()
        config = self._sources.config()
        level_name = str(user_info.get("level") or "")

        cooldown_seconds = 0
        cooldown_text = ""
        level_cd = user_info.get("level_up_cd")
        if level_cd:
            passed = self._sources.date_diff(self._sources.now(), level_cd)
            total = int(config.level_up_cd) * 60
            if passed < total:
                cooldown_seconds = total - passed
                cooldown_text = f"⏳ 冷却中，还需{int(config.level_up_cd) - (passed // 60)}分钟"

        need_tribulation = False
        rank_levels = self._sources.rank_levels()
        if level_name.endswith("圆满") and level_name in rank_levels and config.tribulation_min_level in rank_levels:
            need_tribulation = rank_levels.index(level_name) >= rank_levels.index(config.tribulation_min_level)

        dr_count = self._sources.goods_num(user_id, DR_ELIXIR_ID)
        drjd_count = self._sources.goods_num(user_id, DRJD_ELIXIR_ID)
        dr_info = self._sources.item_info(DR_ELIXIR_ID) or {}
        drjd_info = self._sources.item_info(DRJD_ELIXIR_ID) or {}
        can_try = summary.next_level is not None and not need_tribulation
        methods = [
            {"guide_key": "breakthrough_direct", "available": can_try},
            {
                "guide_key": "breakthrough_dr",
                "available": can_try and dr_count > 0,
                "item_name": str(dr_info.get("name", "渡厄丹")),
                "item_desc": str(dr_info.get("desc", "")),
                "item_count": str(dr_count),
            },
            {
                "guide_key": "breakthrough_drjd",
                "available": can_try and drjd_count > 0,
                "item_name": str(drjd_info.get("name", "渡厄金丹")),
                "item_desc": str(drjd_info.get("desc", "")),
                "item_count": str(drjd_count),
            },
        ]
        return {
            "level": summary.level_name,
            "next_level": summary.next_level,
            "exp": str(summary.exp),
            "need_exp": str(summary.need_exp) if summary.next_level else None,
            "remaining": str(summary.remaining_exp),
            "status_text": summary.status_text,
            "rate": str(summary.breakthrough_rate),
            "cooldown_seconds": int(cooldown_seconds),
            "cooldown_text": cooldown_text,
            "need_tribulation": need_tribulation,
            "tribulation_text": (
                f"道友当前境界{level_name}需要渡劫才能突破，请在 QQ 使用【渡劫】指令" if need_tribulation else ""
            ),
            "methods": methods,
            "server_now": self._sources.epoch_now(),
        }

    # -- /backpack ---------------------------------------------------------------

    def _backpack_items(self, user_id) -> list[dict]:
        """与 QQ 背包同一合并口径（按 物品ID + 名称 + 类型 合并数量），排序沿用 QQ 各分区规则。"""
        equipment_order, skill_order, herb_order = self._sources.rank_orders()

        def rank_index(level, order):
            for index, name in enumerate(order):
                if name in str(level):
                    return index
            return 999

        merged: dict[tuple, dict] = {}
        for row in self._sources.back(user_id):
            if int(row.get("goods_num", 0) or 0) <= 0:
                continue
            key = (row["goods_id"], row["goods_name"], row.get("goods_type", ""))
            entry = merged.setdefault(key, {
                "goods_id": int(row["goods_id"]),
                "name": str(row["goods_name"]),
                "type": str(row.get("goods_type", "") or ""),
                "count": 0,
                "bind": 0,
                "equipped": False,
            })
            entry["count"] += int(row.get("goods_num", 0) or 0)
            entry["bind"] += int(row.get("bind_num", 0) or 0)
            if int(row.get("state", 0) or 0) == 1:
                entry["equipped"] = True

        result = []
        for entry in merged.values():
            info = self._sources.item_info(entry["goods_id"])
            if not info:
                continue
            goods_type = entry["type"]
            category = _CATEGORY_BY_TYPE.get(goods_type, "other")
            if goods_type == "装备":
                sub = str(info.get("item_type", ""))
                if sub not in ("法器", "防具"):
                    continue
                sort_key = (0 if sub == "法器" else 1, 0 if entry["equipped"] else 1,
                            rank_index(info.get("level", ""), equipment_order), entry["name"])
            elif goods_type == "技能":
                sub = str(info.get("item_type", ""))
                skill_types = ("功法", "神通", "辅修功法", "身法", "瞳术")
                if sub not in skill_types:
                    continue
                entry["equipped"] = False
                sort_key = (skill_types.index(sub), rank_index(info.get("level", ""), skill_order), entry["name"])
            elif goods_type == "丹药":
                buff_type = info.get("buff_type", "未知")
                sub = _ELIXIR_TYPE_NAMES.get(buff_type, f"{buff_type}类丹药")
                entry["equipped"] = False
                sort_key = (_ELIXIR_TYPE_ORDER.get(buff_type, 999), entry["name"])
            elif goods_type == "药材":
                sub = str(info.get("level", ""))
                if sub not in herb_order:
                    continue
                entry["equipped"] = False
                sort_key = (herb_order.index(sub), entry["name"])
            else:
                if goods_type not in _OTHER_TYPE_ORDER:
                    continue
                sub = goods_type
                entry["equipped"] = False
                sort_key = (_OTHER_TYPE_ORDER.index(goods_type), entry["name"])
            entry["category"] = category
            entry["sub"] = sub
            entry["usable"] = self._use_rule(entry, info)[0] is not None
            entry["_sort"] = sort_key
            result.append(entry)
        category_order = {key: index for index, (key, _label) in enumerate(BACKPACK_CATEGORIES)}
        result.sort(key=lambda it: (category_order[it["category"]], it["_sort"]))
        return result

    def _use_rule(self, entry: dict, info: dict) -> tuple[int | None, str]:
        """``(可用数量上限 | None, 说明)``；``None`` 表示不给 ``使用`` 指令。"""
        goods_type = entry["type"]
        name = str(info.get("name") or entry["name"])
        if goods_type == "装备" and entry["equipped"]:
            return None, "已装备"
        if goods_type in _USE_WITH_QUANTITY:
            limit = min(int(entry["count"]), int(self._sources.config().max_goods_num))
        elif goods_type in _USE_SINGLE:
            limit = 1
        elif goods_type == "特殊道具":
            return None, f"请在 QQ 发送【道具使用 {name}】使用此道具"
        else:
            return None, "该物品不能用「使用」指令"
        if limit < 1:
            return None, "数量不足"
        if not item_name_usable(name):
            return None, "请在 QQ 发送「我的背包」查看用法"
        return limit, ""

    def backpack(self, user_id, *, cat: str = "all", q: str = "", page: Any = 1) -> dict:
        self._profile(user_id)
        cat = cat if cat in dict(BACKPACK_CATEGORIES) else "all"
        query = str(q or "").strip()[:30]
        try:
            page_no = max(1, int(page))
        except (TypeError, ValueError):
            page_no = 1
        items = self._backpack_items(user_id)
        counts = {key: 0 for key, _label in BACKPACK_CATEGORIES}
        for item in items:
            counts["all"] += 1
            counts[item["category"]] += 1
        selected = [it for it in items if cat == "all" or it["category"] == cat]
        if query:
            needle = query.casefold()
            selected = [it for it in selected if needle in it["name"].casefold()]
        total = len(selected)
        pages = max(1, (total + BACKPACK_PAGE_SIZE - 1) // BACKPACK_PAGE_SIZE)
        page_no = min(page_no, pages)
        start = (page_no - 1) * BACKPACK_PAGE_SIZE
        return {
            "categories": [
                {"key": key, "label": label, "count": counts[key]} for key, label in BACKPACK_CATEGORIES
            ],
            "cat": cat,
            "q": query,
            "page": page_no,
            "pages": pages,
            "total": total,
            "items": [
                {
                    "goods_id": it["goods_id"],
                    "name": it["name"],
                    "type": it["type"],
                    "sub": it["sub"],
                    "count": str(it["count"]),
                    "bind": str(it["bind"]),
                    "equipped": bool(it["equipped"]),
                    "usable": bool(it["usable"]),
                }
                for it in selected[start:start + BACKPACK_PAGE_SIZE]
            ],
        }

    # -- /items/<goods_id> -------------------------------------------------------

    def item(self, user_id, goods_id) -> dict:
        self._profile(user_id)
        try:
            goods_id = int(goods_id)
        except (TypeError, ValueError):
            raise NotFound(str(goods_id)) from None
        entry = next((it for it in self._backpack_items(user_id) if it["goods_id"] == goods_id), None)
        if entry is None:
            raise NotFound(str(goods_id))
        info = self._sources.item_info(goods_id) or {}
        limit, note = self._use_rule(entry, info)
        use = None
        if limit is not None:
            item_name = str(info.get("name") or entry["name"])
            use = {
                "guide_key": "use_item",
                "item_name": item_name,
                "max_quantity": limit,
                "command": use_item_command(item_name, 1, limit),
                "hint": CONFIRM_USE_HINT if entry["type"] == "技能" else "",
            }
        return {
            "goods_id": goods_id,
            "name": entry["name"],
            "type": entry["type"],
            "sub": entry["sub"],
            "level": str(info.get("level", "") or ""),
            "desc": str(info.get("desc", "") or ""),
            "count": str(entry["count"]),
            "bind": str(entry["bind"]),
            "equipped": bool(entry["equipped"]),
            "use": use,
            "note": note,
        }

    # -- /guides -----------------------------------------------------------------

    def guides(self) -> dict:
        return {"guides": guides_payload()}


__all__ = [
    "BACKPACK_CATEGORIES",
    "CharacterMissing",
    "NotFound",
    "OVERVIEW_SECTIONS",
    "PlayerWebReadModels",
    "PlayerWebSources",
    "RANK_BOARDS",
    "int_str",
    "new_error_id",
]
