"""玩家网页读模型（技术方案 7.1 / 7.2）：字段映射、大数字符串、不含玩家 ID、排行 / 修炼 / 突破 / 背包 / 物品规则。

数据源用假的 ``PlayerWebSources``；``build_profile_detail`` / ``build_exp_summary`` / ``build_combat_status``
换成固定结果（其本身与 QQ 回复的一致性由 ``test_player_web_extraction`` 金样保证），日常走真实的
``build_daily_status`` + 假读取器。
"""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from nonebot_plugin_xiuxian_2.features.player_web import read_models
from nonebot_plugin_xiuxian_2.features.player_web.guide_commands import CONFIRM_USE_HINT
from nonebot_plugin_xiuxian_2.features.player_web.rank_reader import PlayerRank
from nonebot_plugin_xiuxian_2.features.player_web.read_models import (
    BACKPACK_PAGE_SIZE,
    OVERVIEW_SECTIONS,
    RANK_LIMIT,
    CharacterMissing,
    NotFound,
    PlayerWebReadModels,
    PlayerWebSources,
)

USER_ID = "SECRET-UID-0001"
NOW = 1_900_000_000
BIG_STONE = 123456789012345678901


class Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def _record(self, message, *args, **kwargs):
        self.lines.append(str(message))

    info = warning = error = debug = exception = _record


class FakeDailyReaders:
    dual_base_limit = 3
    work_limit = 3
    battle_limit = 3

    def __init__(self) -> None:
        self.fail: set[str] = set()

    def _check(self, name):
        if name in self.fail:
            raise RuntimeError(f"{name} boom {USER_ID}")

    def now(self):
        return datetime.fromtimestamp(NOW)

    def dual_used(self, user_id):
        self._check("dual_used")
        return 1

    def impart_info(self, user_id):
        return None

    def main_buff(self, user_id):
        return None

    def mix_elixir_info(self, user_id):
        self._check("mix_elixir_info")
        return None

    def sect_config(self):
        return {"每日宗门任务次上限": 3, "宗门丹房参数": {"领取贡献度要求": 100}}

    def active_sect_task(self, user_id):
        return None

    def work_num(self, user_id):
        self._check("work_num")
        return 2

    def impart_pk_data(self, user_id):
        self._check("impart_pk_data")
        return {"pk_num": 0, "impart_num": 4}

    def sect_info(self, sect_id):
        return {"elixir_room_level": 1}

    def battle_count(self, user_id):
        return 3

    def current_rift(self):
        return None

    def user_cd(self, user_id):
        return None

    def rift_info(self, user_id):
        return {}

    def training_info(self, user_id):
        return {"last_time": None}

    def illusion_info(self, user_id):
        return {"today_choice": 1}

    def dungeon_status(self, user_id):
        return None


class FakeBuff:
    def get_user_weapon_data(self):
        return {"name": "青锋剑", "level": "凡品", "user_id": USER_ID}

    def get_user_armor_buff_data(self):
        return None


ITEMS = {
    1999: {"name": "渡厄丹", "type": "丹药", "buff_type": "level_up_rate", "desc": "突破失败不掉修为"},
    1998: {"name": "渡厄金丹", "type": "丹药", "buff_type": "level_up_rate", "desc": "必定突破"},
    101: {"name": "青锋剑", "item_type": "法器", "level": "凡品", "desc": "一把剑"},
    102: {"name": "玄甲", "item_type": "防具", "level": "凡品"},
    103: {"name": "残破戒指", "item_type": "饰品", "level": "凡品"},
    201: {"name": "青木诀", "item_type": "功法", "level": "人阶上品"},
    301: {"name": "一品灵草", "level": "一品药材"},
    401: {"name": "聚灵旗", "type": "聚灵旗"},
    402: {"name": "神秘钥匙", "type": "特殊道具"},
    403: {"name": "灵石 袋", "type": "礼包"},
    404: {"name": "炼丹炉", "type": "炼丹炉"},
}


class FakeSources(PlayerWebSources):
    def __init__(self) -> None:
        self.user_info: dict | None = {
            "user_id": USER_ID,
            "user_name": "青云子",
            "level": "感气境初期",
            "stone": BIG_STONE,
            "user_stamina": 80,
            "sect_id": 7,
            "sect_task": 0,
            "sect_contribution": 0,
            "is_sign": 0,
            "root_type": "火",
            "root_level": 0,
            "level_up_cd": None,
        }
        self.fail: set[str] = set()
        self.calls: dict[str, int] = {}
        self.daily = FakeDailyReaders()
        self.cd: dict | None = None
        self.pending: dict | None = None
        self.goods: dict[int, int] = {}
        self.back_rows: list[dict] = []
        self.rows: dict[str, list] = {}
        self.cfg = SimpleNamespace(
            closing_exp=60, max_stamina=500, stamina_recovery_points=1, level_up_cd=30,
            tribulation_min_level="元婴境圆满", max_goods_num=10,
        )

    def _hit(self, name: str):
        self.calls[name] = self.calls.get(name, 0) + 1
        if name in self.fail:
            raise RuntimeError(f"{name} failed for {USER_ID}")

    def profile(self, user_id):
        self._hit("profile")
        return None if self.user_info is None else dict(self.user_info)

    def config(self):
        return self.cfg

    def now(self):
        return datetime.fromtimestamp(NOW)

    def epoch_now(self):
        return NOW

    def buff_data(self, user_id):
        self._hit("buff_data")
        return FakeBuff()

    def final_attributes(self, user_id, user_info, buff_data):
        self._hit("final_attributes")
        return {"current_hp": 900, "current_mp": 700}

    def root_rate(self, user_id, user_info):
        return 1.5

    def level_data(self):
        return {}

    def level_rate_data(self):
        return {}

    def levels(self):
        return ["江湖好手", "感气境初期"]

    def level_power(self, level):
        return 1

    def rank_levels(self):
        return ["江湖好手", "感气境初期", "感气境圆满", "元婴境圆满", "化神境圆满"]

    def date_diff(self, new_time, old_time):
        return int((new_time - old_time).total_seconds())

    def title_name(self, user_id):
        self._hit("title_name")
        return "问道者"

    def natal(self, user_id):
        self._hit("natal")
        return {"name": "紫霄剑", "level": 3}

    def dual_status(self, user_id):
        self._hit("dual_status")
        return "on"

    def user_cd(self, user_id):
        self._hit("user_cd")
        return self.cd

    def training_pending(self, user_id):
        return self.pending

    def goods_num(self, user_id, goods_id):
        return self.goods.get(goods_id, 0)

    def back(self, user_id):
        self._hit("back")
        return [dict(row) for row in self.back_rows]

    def item_info(self, goods_id):
        info = ITEMS.get(int(goods_id))
        if info is None and 5000 <= int(goods_id) < 6000:
            return {"name": f"回春丹{goods_id}", "buff_type": "hp"}
        return None if info is None else dict(info)

    def rank_rows(self, method):
        self._hit("rank_rows")
        return list(self.rows.get(method, []))

    def daily_readers(self):
        self._hit("daily_readers")
        return self.daily

    def rank_orders(self):
        return ("仙器", "凡品"), ("天阶", "人阶"), ("一品药材", "二品药材")


class FakeRankReader:
    def __init__(self, rank=PlayerRank(12, 5, NOW - 30)) -> None:
        self.rank = rank
        self.fail = False

    def read(self, user_id):
        if self.fail:
            raise RuntimeError("rank boom")
        return self.rank


def fake_detail(**overrides):
    values = dict(
        user_name="青云子", title_name="问道者", level="感气境初期", root="天灵根", root_type="火",
        root_rate_percent=150, sect_name="青云宗", sect_position="外门弟子", register_no=128,
        exp_message="还需750修为可突破！", breakthrough_rate=52, power=1520.9,
        main_buff_name="青木诀", sub_buff_name="无", sec_buff_name="无", effect1_buff_name="无",
        effect2_buff_name="无", partner_info="无", mentor_info="无", apprentice_info="无",
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def fake_summary(**overrides):
    values = dict(
        exp=98765432109876543210, cap_exp=3000, next_level="感气境中期", need_exp=2000, remaining_exp=750,
        efficiency_percent=180, exp_per_min=120, level_name="感气境初期", status_text="还需750修为",
        breakthrough_rate=52,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def fake_combat(**overrides):
    values = dict(
        hp=900, max_hp=1000, mp=700, max_mp=1000, attack=1200.7, crit_rate=12, crit_damage=150,
        damage_reduction=8, crit_resist=3, crit_damage_reduction=0, armor_penetration=5, speed=120,
        boss_damage_bonus=10, efficiency_percent=180, atk_practice=12, hp_practice=8, mp_practice=5,
        accessory_lines=("攻击 +5%",), set_bonus_lines=(),
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class ReadModelCase(unittest.TestCase):
    def setUp(self) -> None:
        self.sources = FakeSources()
        self.rank_reader = FakeRankReader()
        self.log = Log()
        self.models = PlayerWebReadModels(self.sources, rank_reader=self.rank_reader, log=self.log)
        self.builders = {}
        for name, factory in (
            ("build_profile_detail", fake_detail),
            ("build_exp_summary", fake_summary),
            ("build_combat_status", fake_combat),
        ):
            patcher = mock.patch.object(read_models, name, side_effect=lambda *a, _f=factory, **k: _f())
            self.builders[name] = patcher.start()
            self.addCleanup(patcher.stop)

    def assert_no_user_id(self, payload) -> None:
        self.assertNotIn(USER_ID, json.dumps(payload, ensure_ascii=False))
        self.assertNotIn("user_id", json.dumps(payload, ensure_ascii=False))


class MeAndOverviewTests(ReadModelCase):
    def test_me(self) -> None:
        data = self.models.me(USER_ID, expires_in=3600)
        self.assertEqual(data, {"expires_in": 3600, "name": "青云子", "level": "感气境初期", "daily_todo": 6})
        self.assert_no_user_id(data)

    def test_me_survives_daily_failure(self) -> None:
        self.sources.fail.add("daily_readers")
        self.assertIsNone(self.models.me(USER_ID, expires_in=10)["daily_todo"])
        self.assertTrue(any("定位号=" in line for line in self.log.lines))

    def test_overview_sections_and_big_numbers(self) -> None:
        data = self.models.overview(USER_ID)
        self.assertEqual(data["server_now"], NOW)
        self.assertEqual(tuple(data["sections"]), OVERVIEW_SECTIONS)
        for name, section in data["sections"].items():
            self.assertTrue(section["ok"], name)
        sections = {name: section["data"] for name, section in data["sections"].items()}
        self.assertEqual(sections["resources"]["stone"], str(BIG_STONE))
        self.assertEqual(sections["resources"]["power"], "1520")
        self.assertEqual(sections["resources"]["exp_rank"], "12")
        self.assertEqual(sections["resources"]["stone_rank"], "5")
        self.assertEqual(sections["cultivation"]["exp"], "98765432109876543210")
        self.assertEqual(sections["identity"]["register_no"], "128")
        self.assertEqual(sections["combat"]["atk"], "1200")
        self.assertEqual(sections["combat"]["crit_rate"], "12.00")
        self.assertEqual(sections["combat"]["practice"]["atk"], {"level": "12", "bonus_percent": "48"})
        self.assertEqual(sections["gear"]["weapon"], {"name": "青锋剑", "level": "凡品"})
        self.assertIsNone(sections["gear"]["armor"])
        self.assertEqual(sections["gear"]["natal_treasure"], {"name": "紫霄剑", "level": "3"})
        self.assertEqual(sections["relations"]["dual_protection"], "🔓 开启")
        self.assertEqual(sections["current"]["state"], "idle")
        self.assert_no_user_id(data)
        json.dumps(data)

    def test_shared_reads_run_once_per_request(self) -> None:
        self.models.overview(USER_ID)
        self.assertEqual(self.builders["build_profile_detail"].call_count, 1)
        self.assertEqual(self.builders["build_combat_status"].call_count, 1)
        self.assertEqual(self.sources.calls["buff_data"], 1)
        self.assertEqual(self.sources.calls["profile"], 1)

    def test_missing_character_on_every_endpoint(self) -> None:
        self.sources.user_info = None
        calls = (
            lambda: self.models.me(USER_ID, expires_in=1),
            lambda: self.models.overview(USER_ID),
            lambda: self.models.daily(USER_ID),
            lambda: self.models.rank(USER_ID, "realm"),
            lambda: self.models.training(USER_ID),
            lambda: self.models.breakthrough(USER_ID),
            lambda: self.models.backpack(USER_ID),
            lambda: self.models.item(USER_ID, 1999),
        )
        for call in calls:
            with self.assertRaises(CharacterMissing):
                call()


class DailyTests(ReadModelCase):
    def test_items_sorted_with_guides(self) -> None:
        data = self.models.daily(USER_ID)
        self.assertEqual(len(data["items"]), 13)
        kinds = [item["kind"] for item in data["items"]]
        order = [read_models.DAILY_KIND_ORDER[kind] for kind in kinds]
        self.assertEqual(order, sorted(order))
        self.assertEqual(data["todo_count"], sum(kind == "todo" for kind in kinds))
        by_key = {item["key"]: item for item in data["items"]}
        self.assertEqual(by_key["sign"]["guide_key"], "daily_sign")
        self.assertEqual(by_key["work"]["guide_key"], "daily_work")
        self.assertNotIn("guide_key", by_key["impart_explore"])
        self.assertNotIn("guide_key", by_key["illusion"])
        for item in data["items"]:
            self.assertNotIn("error_id", item)
        self.assert_no_user_id(data)

    def test_me_todo_matches_daily(self) -> None:
        self.assertEqual(self.models.me(USER_ID, expires_in=1)["daily_todo"], self.models.daily(USER_ID)["todo_count"])


class RankTests(ReadModelCase):
    def test_unknown_board(self) -> None:
        for board in ("level", "../x", "REALM"):
            with self.assertRaises(NotFound):
                self.models.rank(USER_ID, board)

    def test_realm_rows_limit_and_highlight(self) -> None:
        rows = [(f"道友{i}", "化神境圆满", 10**20 - i) for i in range(60)]
        rows[7] = ("青云子", "感气境初期", 999)
        self.sources.rows["realm_top"] = rows
        data = self.models.rank(USER_ID, "")
        self.assertEqual(data["board"], "realm")
        self.assertEqual(len(data["rows"]), RANK_LIMIT)
        self.assertEqual(data["rows"][0], {
            "no": 1, "name": "道友0", "level": "化神境圆满", "value": str(10**20), "is_me": False,
        })
        self.assertTrue(data["rows"][7]["is_me"])
        self.assertEqual(sum(row["is_me"] for row in data["rows"]), 1)
        self.assertEqual(data["me"], {"exp_rank": "12", "stone_rank": "5", "as_of": NOW - 30, "on_board": True})

    def test_value_boards_and_sect_highlight(self) -> None:
        self.sources.rows["stone_top"] = [("甲", BIG_STONE), ("青云子", 1)]
        stone = self.models.rank(USER_ID, "stone")
        self.assertEqual(stone["rows"][0], {"no": 1, "name": "甲", "value": str(BIG_STONE), "is_me": False})
        self.assertTrue(stone["rows"][1]["is_me"])
        self.sources.rows["scale_top"] = [(3, "天剑宗", 900), (7, "青云宗", 500)]
        sect = self.models.rank(USER_ID, "sect")
        self.assertEqual([row["is_me"] for row in sect["rows"]], [False, True])
        self.assertEqual(sect["rows"][1]["name"], "青云宗")
        self.assert_no_user_id(sect)

    def test_unavailable_rank_and_empty_board(self) -> None:
        self.rank_reader.rank = PlayerRank(None, None, None)
        data = self.models.rank(USER_ID, "power")
        self.assertEqual(data["rows"], [])
        self.assertEqual(data["me"], {"exp_rank": None, "stone_rank": None, "as_of": None, "on_board": False})


class TrainingTests(ReadModelCase):
    def test_idle(self) -> None:
        data = self.models.training(USER_ID)
        self.assertEqual((data["state"], data["guide_keys"]), ("idle", ["training", "closing"]))
        self.assertIsNone(data["started_at"])

    def test_closing(self) -> None:
        self.sources.cd = {"type": 1, "create_time": datetime.fromtimestamp(NOW - 600)}
        data = self.models.training(USER_ID)
        self.assertEqual((data["state"], data["guide_keys"], data["started_at"]), ("closing", ["closing_out"], NOW - 600))

    def test_training_pending_and_awaiting(self) -> None:
        self.sources.cd = {"type": 5, "create_time": datetime.fromtimestamp(NOW - 18)}
        self.sources.pending = {"scheduled_time": datetime.fromtimestamp(NOW + 42), "exp_gain": BIG_STONE}
        data = self.models.training(USER_ID)
        self.assertEqual(data["settle_at"], NOW + 42)
        self.assertEqual(data["exp_gain"], str(BIG_STONE))
        self.assertFalse(data["awaiting_settlement"])
        self.assertEqual(data["guide_keys"], [])
        self.sources.pending = {"scheduled_time": datetime.fromtimestamp(NOW - 1), "exp_gain": 1}
        self.assertTrue(self.models.training(USER_ID)["awaiting_settlement"])
        current = self.models.overview(USER_ID)["sections"]["current"]["data"]
        self.assertNotIn("exp_gain", current)

    def test_training_without_pending_row_and_unknown_type(self) -> None:
        self.sources.cd = {"type": 5, "create_time": "bad"}
        data = self.models.training(USER_ID)
        self.assertEqual((data["settle_at"], data["started_at"], data["awaiting_settlement"]), (None, None, False))
        self.sources.cd = {"type": 9}
        self.assertEqual(self.models.training(USER_ID)["state"], "busy")


class BreakthroughTests(ReadModelCase):
    def test_methods_follow_item_counts(self) -> None:
        self.sources.goods = {1999: 2}
        data = self.models.breakthrough(USER_ID)
        methods = {method["guide_key"]: method for method in data["methods"]}
        self.assertTrue(methods["breakthrough_direct"]["available"])
        self.assertTrue(methods["breakthrough_dr"]["available"])
        self.assertEqual(methods["breakthrough_dr"]["item_count"], "2")
        self.assertFalse(methods["breakthrough_drjd"]["available"])
        self.assertEqual(data["exp"], "98765432109876543210")
        self.assertEqual((data["cooldown_seconds"], data["need_tribulation"]), (0, False))

    def test_cooldown(self) -> None:
        self.sources.user_info["level_up_cd"] = datetime.fromtimestamp(NOW) - timedelta(minutes=10)
        data = self.models.breakthrough(USER_ID)
        self.assertEqual(data["cooldown_seconds"], 20 * 60)
        self.assertIn("还需20分钟", data["cooldown_text"])

    def test_tribulation_and_top_level(self) -> None:
        self.sources.user_info["level"] = "化神境圆满"
        self.sources.goods = {1999: 1, 1998: 1}
        data = self.models.breakthrough(USER_ID)
        self.assertTrue(data["need_tribulation"])
        self.assertIn("渡劫", data["tribulation_text"])
        self.assertFalse(any(method["available"] for method in data["methods"]))
        self.sources.user_info["level"] = "感气境圆满"
        self.assertFalse(self.models.breakthrough(USER_ID)["need_tribulation"])
        with mock.patch.object(read_models, "build_exp_summary", return_value=fake_summary(next_level=None)):
            top = self.models.breakthrough(USER_ID)
        self.assertIsNone(top["need_exp"])
        self.assertFalse(any(method["available"] for method in top["methods"]))


def _row(goods_id, name, goods_type, num, bind=0, state=0):
    return {"goods_id": goods_id, "goods_name": name, "goods_type": goods_type, "goods_num": num,
            "bind_num": bind, "state": state, "user_id": USER_ID}


class BackpackTests(ReadModelCase):
    def setUp(self) -> None:
        super().setUp()
        self.sources.back_rows = [
            _row(1999, "渡厄丹", "丹药", 3, bind=1),
            _row(1999, "渡厄丹", "丹药", 20),
            _row(101, "青锋剑", "装备", 1, state=1),
            _row(102, "玄甲", "装备", 1),
            _row(103, "残破戒指", "装备", 1),
            _row(201, "青木诀", "技能", 1),
            _row(301, "一品灵草", "药材", 4),
            _row(401, "聚灵旗", "聚灵旗", 1),
            _row(402, "神秘钥匙", "特殊道具", 1),
            _row(403, "灵石 袋", "礼包", 2),
            _row(404, "炼丹炉", "炼丹炉", 1),
            _row(888, "未知之物", "丹药", 1),
            _row(1998, "渡厄金丹", "丹药", 0),
        ]

    def test_merge_filter_and_categories(self) -> None:
        data = self.models.backpack(USER_ID)
        names = [item["name"] for item in data["items"]]
        self.assertEqual(names, ["青锋剑", "玄甲", "青木诀", "渡厄丹", "一品灵草", "聚灵旗", "神秘钥匙", "炼丹炉", "灵石 袋"])
        counts = {cat["key"]: cat["count"] for cat in data["categories"]}
        self.assertEqual(counts, {"all": 9, "equip": 2, "skill": 1, "elixir": 1, "herb": 1, "other": 4})
        by_name = {item["name"]: item for item in data["items"]}
        self.assertEqual((by_name["渡厄丹"]["count"], by_name["渡厄丹"]["bind"]), ("23", "1"))
        self.assertEqual(by_name["渡厄丹"]["sub"], "突破丹药")
        self.assertTrue(by_name["青锋剑"]["equipped"])
        self.assertFalse(by_name["青锋剑"]["usable"])
        self.assertTrue(by_name["玄甲"]["usable"])
        self.assertFalse(by_name["神秘钥匙"]["usable"])
        self.assertFalse(by_name["灵石 袋"]["usable"])
        self.assertFalse(by_name["炼丹炉"]["usable"])
        self.assertFalse(by_name["一品灵草"]["usable"])
        self.assert_no_user_id(data)

    def test_category_search_and_bad_params(self) -> None:
        elixir = self.models.backpack(USER_ID, cat="elixir")
        self.assertEqual([item["name"] for item in elixir["items"]], ["渡厄丹"])
        self.assertEqual(self.models.backpack(USER_ID, cat="weird")["cat"], "all")
        found = self.models.backpack(USER_ID, q="  渡厄 ")
        self.assertEqual((found["q"], found["total"]), ("渡厄", 1))
        self.assertEqual(self.models.backpack(USER_ID, q="x" * 50)["q"], "x" * 30)
        self.assertEqual(self.models.backpack(USER_ID, cat="skill", q="渡厄")["total"], 0)
        self.assertEqual(self.models.backpack(USER_ID, page="abc")["page"], 1)

    def test_pagination(self) -> None:
        self.sources.back_rows = [_row(5000 + i, f"回春丹{5000 + i}", "丹药", 1) for i in range(BACKPACK_PAGE_SIZE + 5)]
        first = self.models.backpack(USER_ID)
        self.assertEqual((first["page"], first["pages"], first["total"], len(first["items"])), (1, 2, 25, 20))
        last = self.models.backpack(USER_ID, page=99)
        self.assertEqual((last["page"], len(last["items"])), (2, 5))
        self.assertEqual(self.models.backpack(USER_ID, page=-3)["page"], 1)
        self.sources.back_rows = []
        empty = self.models.backpack(USER_ID, page=5)
        self.assertEqual((empty["page"], empty["pages"], empty["items"]), (1, 1, []))

    def test_item_use_limits(self) -> None:
        elixir = self.models.item(USER_ID, "1999")
        self.assertEqual(elixir["use"]["max_quantity"], 10)
        self.assertEqual(elixir["use"]["command"], "使用 渡厄丹 1")
        self.assertEqual(elixir["use"]["hint"], "")
        self.assertEqual(elixir["desc"], "突破失败不掉修为")
        self.sources.cfg.max_goods_num = 100
        self.assertEqual(self.models.item(USER_ID, 1999)["use"]["max_quantity"], 23)
        skill = self.models.item(USER_ID, 201)
        self.assertEqual((skill["use"]["max_quantity"], skill["use"]["hint"]), (1, CONFIRM_USE_HINT))
        self.assertEqual(self.models.item(USER_ID, 102)["use"]["max_quantity"], 1)
        self.assert_no_user_id(elixir)

    def test_item_without_use(self) -> None:
        cases = {
            101: "已装备",
            402: "请在 QQ 发送【道具使用 神秘钥匙】使用此道具",
            403: "请在 QQ 发送「我的背包」查看用法",
            404: "该物品不能用「使用」指令",
            301: "该物品不能用「使用」指令",
        }
        for goods_id, note in cases.items():
            with self.subTest(goods_id=goods_id):
                data = self.models.item(USER_ID, goods_id)
                self.assertIsNone(data["use"])
                self.assertEqual(data["note"], note)

    def test_item_not_found(self) -> None:
        for goods_id in (1998, 888, 7777, "abc", "1.5", None):
            with self.subTest(goods_id=goods_id):
                with self.assertRaises(NotFound):
                    self.models.item(USER_ID, goods_id)

    def test_guides(self) -> None:
        keys = [guide["key"] for guide in self.models.guides()["guides"]]
        self.assertIn("use_item", keys)
        self.assertIn("web_entry", keys)


if __name__ == "__main__":
    unittest.main()
