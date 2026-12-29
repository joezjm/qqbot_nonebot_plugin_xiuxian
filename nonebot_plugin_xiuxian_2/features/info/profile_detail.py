"""`我的修仙信息` 的档案计算（从 `user_info.get_user_xiuxian_info` 原样移出）。

纯计算：所有读取经 ``readers`` 注入，本模块不访问数据库、不写入。
QQ 侧由 ``get_user_xiuxian_info`` 先写 ``last_check_info_time``、读排名，再调用这里；
网页侧传只读读法。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence

from ...core.number_format import number_to

NO_NAME_TEXT = "无名氏(发送修仙改名+道号更新)"


class ProfileReaders(Protocol):
    def final_attributes(self, user_id, user_info, buff_data, impart_provider) -> Mapping | None: ...
    def root_rate(self, user_id, user_info) -> float: ...
    def level_data(self) -> Mapping: ...
    def level_rate_data(self) -> Mapping: ...
    def levels(self) -> Sequence[str]: ...
    def level_power(self, level) -> int: ...
    def sect_name(self, sect_id) -> str | None: ...
    def sect_positions(self) -> Mapping: ...
    def partner(self, user_id) -> Mapping: ...
    def mentor(self, user_id) -> Mapping: ...
    def apprentice_ids(self, user_id, mentor_data) -> list: ...
    def user_names(self, relation_ids, apprentice_ids) -> Mapping: ...
    def natal(self, user_id) -> Mapping | None: ...


@dataclass(frozen=True)
class ProfileDetail:
    user_id: str
    user_name: str
    title_name: Any
    level: str
    exp: Any
    stone: Any
    power: int
    root: str
    root_type: str
    root_rate_percent: int
    exp_message: str
    breakthrough_rate: Any
    atkpractice: Any
    hppractice: Any
    mppractice: Any
    final_atk: Any
    sect_name: str
    sect_position: str
    main_buff_name: str
    sub_buff_name: str
    sec_buff_name: str
    effect1_buff_name: str
    effect2_buff_name: str
    weapon_name: str
    armor_name: str
    partner_info: str
    mentor_info: str
    apprentice_info: str
    natal_name_level: str
    register_no: int
    exp_rank: int
    stone_rank: int

    @property
    def relationship_info(self) -> str:
        return f"道侣：{self.partner_info}；师父：{self.mentor_info}；徒弟：{self.apprentice_info}"

    @property
    def detail_map(self) -> dict:
        return {
            "ID": f"{self.user_id}",
            "道号": f"{self.user_name}",
            "称号": f"{self.title_name}" if self.title_name else "无",
            "境界": f"{self.level}",
            "修为": f"{number_to(self.exp)}",
            "灵石": f"{number_to(self.stone)}",
            "战力": f"{number_to(self.power)}",
            "灵根": f"{self.root}({self.root_type}+{self.root_rate_percent}%)",
            "突破状态": f"{self.exp_message}概率：{self.breakthrough_rate}%",
            "修炼等级": f"攻修{self.atkpractice}级，元血{self.hppractice}级，灵海{self.mppractice}级",
            "攻击力": f"{number_to(self.final_atk)}",
            "所在宗门": self.sect_name,
            "宗门职位": self.sect_position,
            "主修功法": self.main_buff_name,
            "辅修功法": self.sub_buff_name,
            "副修神通": self.sec_buff_name,
            "身法": self.effect1_buff_name,
            "瞳术": self.effect2_buff_name,
            "法器": self.weapon_name,
            "防具": self.armor_name,
            "道侣": self.partner_info,
            "师父": self.mentor_info,
            "徒弟": self.apprentice_info,
            "关系": self.relationship_info,
            "本命法宝": self.natal_name_level,
            "注册位数": f"第{int(self.register_no)}人",
            "修为排行": f"第{int(self.exp_rank)}位",
            "灵石排行": f"第{int(self.stone_rank)}位",
        }

    @property
    def text(self) -> str:
        title_line = f"\n称号: {self.title_name}" if self.title_name else ""
        return f"""
道号: {self.user_name}{title_line}
境界: {self.level}
修为: {number_to(self.exp)}
灵石: {number_to(self.stone)}
战力: {number_to(self.power)}
灵根: {self.root}({self.root_type}+{self.root_rate_percent}%)
突破状态: {self.exp_message}概率：{self.breakthrough_rate}%
攻击力: {number_to(self.final_atk)}
攻修等级: {self.atkpractice}级
元血等级: {self.hppractice}级
灵海等级: {self.mppractice}级
所在宗门: {self.sect_name}
宗门职位: {self.sect_position}
主修功法: {self.main_buff_name}
辅修功法: {self.sub_buff_name}
副修神通: {self.sec_buff_name}
身法: {self.effect1_buff_name}
瞳术: {self.effect2_buff_name}
法器: {self.weapon_name}
防具: {self.armor_name}
关系：{self.relationship_info}
本命法宝: {self.natal_name_level}
注册位数: 第{int(self.register_no)}人
修为排行: 第{int(self.exp_rank)}位
灵石排行: 第{int(self.stone_rank)}位"""


def _buff_display(data) -> str:
    if data is not None:
        return f"{data['name']}({data['level']})"
    return "无"


def _affection_level(affection) -> str:
    if affection >= 10000:
        return "💖 深情厚谊"
    if affection >= 5000:
        return "💕 心有灵犀"
    if affection >= 1000:
        return "💗 初识情愫"
    return "💓 缘分伊始"


def build_profile_detail(
    user_info,
    *,
    buff_data,
    rank,
    title_name,
    impart_provider=None,
    readers: ProfileReaders,
) -> ProfileDetail:
    """计算档案全字段。``rank`` 为 ``(修为排行, 灵石排行)``；不写入任何数据。"""
    user_id = user_info["user_id"]
    user_name = user_info["user_name"]
    user_num = user_info["id"]
    user_rank = int(rank[0])
    user_stone = int(rank[1])
    if not user_name:
        user_name = NO_NAME_TEXT

    final_attr = readers.final_attributes(user_id, user_info, buff_data, impart_provider)
    final_atk = final_attr["final_atk"] if final_attr else user_info["atk"]

    level_rate = readers.root_rate(user_id, user_info)
    realm_rate = readers.level_data()[user_info["level"]]["spend"]
    level_rate_data = readers.level_rate_data()
    sect_id = user_info["sect_id"]
    if sect_id:
        sectmsg = readers.sect_name(sect_id)
        sectmsg = sectmsg if sectmsg is not None else "宗门记录不存在"
        positions = readers.sect_positions()
        position = user_info.get("sect_position")
        position_data = positions.get(str(position)) if position is not None else None
        sectzw = position_data.get("title") if isinstance(position_data, dict) else None
        sectzw = sectzw if sectzw is not None else "宗门职位未登记"
    else:
        sectmsg = "无宗门"
        sectzw = "无"

    levels = readers.levels()
    list_all = len(levels) - 1
    now_index = levels.index(user_info["level"])
    if list_all == now_index:
        exp_meg = "位面至高"
    else:
        is_updata_level = levels[now_index + 1]
        need_exp = readers.level_power(is_updata_level)
        get_exp = need_exp - user_info["exp"]
        if get_exp > 0:
            exp_meg = f"还需{number_to(get_exp)}修为可突破！"
        else:
            exp_meg = "可突破！"

    partner_data = readers.partner(user_id)
    mentor_data = readers.mentor(user_id)
    mentor_id = mentor_data.get("mentor_id")
    apprentice_ids = readers.apprentice_ids(user_id, mentor_data)
    partner_user_id = partner_data.get("partner_id")
    relation_ids = [user for user in (partner_user_id, mentor_id) if user is not None]
    names = readers.user_names(relation_ids, apprentice_ids) if relation_ids or apprentice_ids else {}
    if not partner_data or partner_data.get("partner_id") is None:
        partner_info = "无"
    else:
        partner_user_id = partner_data["partner_id"]
        affection_level = _affection_level(partner_data["affection"])
        partner_info = f"{names[partner_user_id]} ({affection_level})" if partner_user_id in names else "无"

    if mentor_id:
        mentor_info = names[mentor_id] if mentor_id in names else "数据异常"
    else:
        mentor_info = "无"

    apprentice_names = [names[apprentice_id] for apprentice_id in apprentice_ids if apprentice_id in names]
    apprentice_info = "、".join(apprentice_names[:3]) if apprentice_names else "无"
    if len(apprentice_names) > 3:
        apprentice_info += f"等{len(apprentice_names)}人"

    user_main_buff_date = buff_data.get_user_main_buff_data()
    user_sub_buff_date = buff_data.get_user_sub_buff_data()
    user_sec_buff_date = buff_data.get_user_sec_buff_data()
    user_effect1_buff_date = buff_data.get_user_effect1_buff_data()
    user_effect2_buff_date = buff_data.get_user_effect2_buff_data()
    user_weapon_data = buff_data.get_user_weapon_data()
    user_armor_data = buff_data.get_user_armor_buff_data()

    leveluprate = int(user_info["level_up_rate"])
    number = user_main_buff_date["number"] if user_main_buff_date is not None else 0

    natal_name_level = "无"
    natal_data = readers.natal(user_id)
    if natal_data is not None:
        natal_name_level = f"{natal_data.get('name', '未知法宝')} (Lv.{natal_data.get('level', 0)})"

    return ProfileDetail(
        user_id=user_id,
        user_name=user_name,
        title_name=title_name,
        level=user_info["level"],
        exp=user_info["exp"],
        stone=user_info["stone"],
        power=int(user_info["exp"] * level_rate * realm_rate),
        root=user_info["root"],
        root_type=user_info["root_type"],
        root_rate_percent=int(level_rate * 100),
        exp_message=exp_meg,
        breakthrough_rate=level_rate_data[user_info["level"]] + leveluprate + number,
        atkpractice=user_info["atkpractice"],
        hppractice=user_info["hppractice"],
        mppractice=user_info["mppractice"],
        final_atk=final_atk,
        sect_name=sectmsg,
        sect_position=sectzw,
        main_buff_name=_buff_display(user_main_buff_date),
        sub_buff_name=_buff_display(user_sub_buff_date),
        sec_buff_name=_buff_display(user_sec_buff_date),
        effect1_buff_name=_buff_display(user_effect1_buff_date),
        effect2_buff_name=_buff_display(user_effect2_buff_date),
        weapon_name=_buff_display(user_weapon_data),
        armor_name=_buff_display(user_armor_data),
        partner_info=partner_info,
        mentor_info=mentor_info,
        apprentice_info=apprentice_info,
        natal_name_level=natal_name_level,
        register_no=user_num,
        exp_rank=user_rank,
        stone_rank=user_stone,
    )
