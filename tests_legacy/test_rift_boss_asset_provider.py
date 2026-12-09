import json
from tests import mysql_client
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.combat_settlement import engine as player_fight
from nonebot_plugin_xiuxian_2.features.rift.presentation import riftmake


def test_player_attribute_builder_uses_explicit_item_provider():
    class Buffs:
        BuffInfo = {"faqi_buff": 7}

        def __init__(self, _user_id):
            pass

    class Natal:
        def __init__(self, _user_id):
            pass

        def exists(self):
            return False

    final = {
        "user_id": "u",
        "nickname": "道友",
        "max_hp": 100,
        "current_hp": 90,
        "max_mp": 80,
        "current_mp": 70,
        "final_atk": 20,
        "exp": 100,
        "crit_rate": 0,
        "crit_damage": 1.5,
        "boss_damage_bonus": 0,
        "damage_reduction": 0,
        "armor_penetration": 0,
    }
    calls = []
    pet_calls = []
    attribute_calls = []
    natal_calls = []

    def lookup(item_id):
        calls.append(item_id)
        return {"name": "法器", "mp_buff": 3}

    def pet_lookup(user_id):
        pet_calls.append(user_id)
        return {"name": "灵宠"}

    def attribute_lookup(user_id, *, ratio, include_current):
        attribute_calls.append((user_id, ratio, include_current))
        return final

    def natal_lookup(user_id):
        natal_calls.append(user_id)
        return {"name": "本命法宝"}

    with patch.object(player_fight, "UserBuffDate", Buffs), patch.object(
        player_fight, "get_player_attributes", return_value=final
    ), patch.object(player_fight, "NatalTreasure", Natal), patch.object(
        player_fight, "get_user_pet_for_battle", return_value=None
    ):
        result = player_fight.get_players_attributes(
            "u",
            level_ratios={"u": 0.5},
            item_provider=lookup,
            pet_provider=pet_lookup,
            attribute_provider=attribute_lookup,
            natal_provider=natal_lookup,
        )

    assert calls == [7]
    assert pet_calls == ["u"]
    assert attribute_calls == [("u", 0.5, True)]
    assert natal_calls == ["u"]
    assert result["本命法宝"]["name"] == "本命法宝"
    assert result["宠物"]["name"] == "灵宠"
    assert result["法器"]["mp_buff"] == 3


def test_rift_boss_skill_provider_reads_current_json_without_cache(tmp_path):
    skill_dir = tmp_path / "功法"
    skill_dir.mkdir()
    skill_path = skill_dir / "boss神通.json"
    skill_path.write_text(json.dumps({"14501": {"name": "first"}}), encoding="utf-8")

    with patch.object(riftmake, "get_paths", return_value=SimpleNamespace(data=tmp_path)):
        first = riftmake.get_rift_battle_boss_skill_data()
        skill_path.write_text(json.dumps({"14502": {"name": "second"}}), encoding="utf-8")
        second = riftmake.get_rift_battle_boss_skill_data()

    assert first == {"14501": {"name": "first"}}
    assert second == {"14502": {"name": "second"}}


def test_rift_boss_skill_provider_degrades_for_missing_or_invalid_json(tmp_path):
    with patch.object(riftmake, "get_paths", return_value=SimpleNamespace(data=tmp_path)):
        assert riftmake.get_rift_battle_boss_skill_data() == {}

        skill_dir = tmp_path / "功法"
        skill_dir.mkdir()
        (skill_dir / "boss神通.json").write_text("not-json", encoding="utf-8")
        assert riftmake.get_rift_battle_boss_skill_data() == {}


def test_rift_battle_item_provider_reads_one_item_without_global_cache(tmp_path):
    skill_dir = tmp_path / "功法"
    equipment_dir = tmp_path / "装备"
    skill_dir.mkdir()
    equipment_dir.mkdir()
    main_path = skill_dir / "主功法.json"
    main_path.write_text(
        json.dumps({"7": {"name": "功法", "level": 3, "rank": 2}}),
        encoding="utf-8",
    )
    (equipment_dir / "法器.json").write_text(
        json.dumps({"8": {"name": "法器", "atk_buff": 0.1}}),
        encoding="utf-8",
    )

    with patch.object(riftmake, "get_paths", return_value=SimpleNamespace(data=tmp_path)):
        main = riftmake.get_rift_battle_item_data("7")
        weapon = riftmake.get_rift_battle_item_data(8)
        missing = riftmake.get_rift_battle_item_data("999")

    assert main["item_type"] == "功法"
    assert main["type"] == "技能"
    assert main["rank"] == 3
    assert main["level"] == 2
    assert weapon["item_type"] == "法器"
    assert missing is None


def test_rift_battle_item_provider_does_not_retain_file_cache(tmp_path):
    skill_dir = tmp_path / "功法"
    skill_dir.mkdir()
    path = skill_dir / "主功法.json"
    path.write_text(json.dumps({"7": {"name": "first"}}), encoding="utf-8")

    with patch.object(riftmake, "get_paths", return_value=SimpleNamespace(data=tmp_path)):
        first = riftmake.get_rift_battle_item_data(7)
        path.write_text(json.dumps({"7": {"name": "second"}}), encoding="utf-8")
        second = riftmake.get_rift_battle_item_data(7)

    assert first["name"] == "first"
    assert second["name"] == "second"

def test_boss_buff_generation_uses_injected_random_source():
    class FixedRandom:
        def __init__(self):
            self.calls = []

        def choice(self, values):
            self.calls.append("choice")
            return values[0]

        def randint(self, start, end):
            self.calls.append("randint")
            return start

        def uniform(self, start, end):
            self.calls.append("uniform")
            return start

    class NoGlobalRandom:
        def __getattr__(self, name):
            raise AssertionError(f"global random used: {name}")

    source = FixedRandom()
    with patch.object(player_fight, "random", NoGlobalRandom()):
        result = player_fight.generate_boss_buff(
            {"jj": "练气境"}, random_source=source
        )

    assert result
    assert source.calls


def test_rift_boss_status_provider_does_not_mutate_boss_snapshot():
    boss = {"name": "墨蛟", "气血": 100, "真元": 50}
    status = [{"墨蛟": {"hp": 1, "mp": 2}}]

    result = riftmake.ignore_rift_battle_boss_status_update(boss, status)

    assert result is None
    assert boss == {"name": "墨蛟", "气血": 100, "真元": 50}


def test_rift_attribute_provider_injects_read_only_impart_provider():
    final = {"user_id": "u", "final_atk": 10}
    with patch.object(riftmake, "get_final_attributes", return_value=final) as calculate:
        result = riftmake.get_rift_battle_final_attributes(
            "u", ratio=0.5, include_current=True
        )

    assert result is final
    calculate.assert_called_once_with(
        "u",
        ratio=0.5,
        include_current=True,
        impart_provider=riftmake.get_rift_battle_impart_data,
        buff_info_provider=riftmake.get_rift_battle_buff_info,
        item_provider=riftmake.get_rift_battle_item_data,
        accessory_provider=riftmake.get_rift_battle_accessory_data,
        tianti_provider=riftmake.get_rift_battle_tianti_data,
        base_provider=riftmake.get_rift_battle_base_attributes,
    )


