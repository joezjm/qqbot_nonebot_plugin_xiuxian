from __future__ import annotations

import tests  # Establish isolated data paths before importing plugin modules.
import json
import nonebot
import pytest
from unittest.mock import Mock, patch

nonebot.init()

from nonebot_plugin_xiuxian_2.features.entertainment.help_menu import (
    EMPTY_MENU_TEXT,
    EntertainmentHelpMenuApplication,
    EntertainmentHelpMenuRepository,
    HelpMenuConfigError,
)
from nonebot_plugin_xiuxian_2.adapters.web.server import app
from nonebot_plugin_xiuxian_2.adapters.web import core
from nonebot_plugin_xiuxian_2.adapters.web import entertainment_menu_web as routes


# 改造前 entertainment_commands.__FUN_HELP__ 原文；默认配置必须逐字一致。
LEGACY_FUN_HELP = """**娱乐帮助**

**日常趣味**
- 今日老婆
- 今日超能力
- 答案之书
- 舔狗日记
- 随机一言
- 历史上的今天
- 肯德基文案
- 搞笑段子
- 弱智吧问答
- 脑筋急转弯

**图片与资讯**
- 每日Bing图
- 摸鱼日报
- 随机猫猫 / 猫猫说 / 猫猫帮助
- 随机二次元 / 随机猫娘 / 抱抱 / 贴贴 / 摸摸
- 番剧（Bangumi）
- 今日番剧 / 番剧周表（别名：每日番剧、番剧日历、每周番剧、番剧总表）
- 番剧盲盒 / 随机番剧
- 宝可梦盲盒 / 宝可梦图鉴
- 热榜图片
- 60S读世界
- 每日60S图片

**音视频**
- 随机点歌
- 随机语音
- 点歌帮助
- 随机小姐姐
- 哈基米

**其他**
- Steam喜加一
- NewAPI
> newapi帮助 / newapi绑定 / newapi查看 / newapi签到 / newapi签到历史 / newapi自动签到 / newapi信息 / newapi删除
- WebDAV
> webdav帮助 / webdav查看 / webdav列表 / webdav信息 / webdav链接 / webdav文件；绑定和删除仅管理员可用
- 链接解析（视频解析 / 解析链接）
- 发含分享链接的消息可自动解析

**小游戏**
- 小游戏帮助
- 五子棋帮助 / 扫雷帮助 / 十点半帮助 / 猜数字帮助 / 猜数谜帮助"""

LEGACY_BUTTONS = (
    ("舔狗日记", "舔狗日记"), ("答案之书", "答案之书"), ("摸鱼日报", "摸鱼日报"),
    ("猫猫", "随机猫猫"), ("二次元", "二次元帮助"), ("宝可梦", "宝可梦盲盒"),
    ("番剧盲盒", "番剧盲盒"), ("今日番剧", "今日番剧"), ("WebDAV", "webdav帮助"),
    ("链接解析", "链接解析"), ("NewAPI", "newapi帮助"), ("小游戏", "小游戏帮助"),
    ("点歌", "点歌帮助"),
)
LEGACY_FOOTER = "翻页：娱乐帮助 页码；小游戏详见「小游戏帮助」。"
CSRF_TOKEN = "entertainment-menu-test-token"


@pytest.fixture
def menu(tmp_path):
    return EntertainmentHelpMenuApplication(EntertainmentHelpMenuRepository(tmp_path / "entertainment_help_menu.json"))


def test_default_menu_matches_legacy_text_buttons_and_footer(menu):
    assert not menu.repository.path.exists()
    view = menu.chat_view()
    assert view.text == LEGACY_FUN_HELP
    assert view.buttons == LEGACY_BUTTONS
    assert view.footer == LEGACY_FOOTER
    assert not menu.repository.path.exists()


def test_hidden_items_drop_lines_buttons_empty_sections_and_games_hint(menu):
    menu.set_visibility(["tiangou_diary", "newapi", "games_help", "games_detail_help"], visible=False)
    view = menu.chat_view()
    assert "- 舔狗日记" not in view.text
    assert "NewAPI" not in view.text and "newapi帮助" not in view.text
    assert "**小游戏**" not in view.text
    assert "- WebDAV\n> webdav帮助" in view.text
    assert ("舔狗日记", "舔狗日记") not in view.buttons
    assert ("NewAPI", "newapi帮助") not in view.buttons
    assert ("小游戏", "小游戏帮助") not in view.buttons
    assert view.footer == "翻页：娱乐帮助 页码。"
    menu.set_visibility(["tiangou_diary"], visible=True)
    assert "- 舔狗日记" in menu.chat_view().text
    assert json.loads(menu.repository.path.read_text(encoding="utf-8")) == {
        "version": 1, "hidden": ["games_detail_help", "games_help", "newapi"],
    }


def test_all_hidden_shows_placeholder_and_reset_restores_default(menu):
    menu.set_visibility(sorted(menu.known_keys()), visible=False)
    view = menu.chat_view()
    assert view.text == f"**娱乐帮助**\n\n{EMPTY_MENU_TEXT}"
    assert view.buttons == ()
    menu.reset()
    assert menu.chat_view().text == LEGACY_FUN_HELP


def test_unknown_keys_reject_whole_batch_without_writing(menu):
    menu.set_visibility(["hitokoto"], visible=False)
    before = menu.repository.path.read_bytes()
    with pytest.raises(ValueError, match="未登记的娱乐帮助条目：not_a_key"):
        menu.set_visibility(["kfc_copywriting", "not_a_key"], visible=False)
    assert menu.repository.path.read_bytes() == before
    assert menu.set_visibility(["kfc_copywriting", " kfc_copywriting "], visible=False) == ["kfc_copywriting"]


def test_stale_stored_keys_are_ignored(menu):
    menu.repository.path.write_text(json.dumps({"version": 1, "hidden": ["removed_item", "hitokoto"]}), encoding="utf-8")
    assert menu.hidden_keys() == frozenset({"hitokoto"})


@pytest.mark.parametrize("raw", ["{not json", "[]", '{"hidden": "hitokoto"}', '{"hidden": [1]}'])
def test_corrupt_config_raises_for_admin_and_chat_falls_back_to_full_menu(menu, raw):
    menu.repository.path.write_text(raw, encoding="utf-8")
    with pytest.raises(HelpMenuConfigError):
        menu.hidden_keys()
    with pytest.raises(HelpMenuConfigError):
        menu.set_visibility(["hitokoto"], visible=False)
    assert menu.repository.path.read_text(encoding="utf-8") == raw
    assert menu.chat_view().text == LEGACY_FUN_HELP


@pytest.fixture
def menu_client(menu, monkeypatch):
    monkeypatch.setattr(core, "ADMIN_IDS", {"test-admin"})
    monkeypatch.setitem(app.config, "TESTING", True)
    monkeypatch.setitem(app.config, "SECRET_KEY", "entertainment-menu-test-secret")
    factory = Mock(return_value=menu)
    monkeypatch.setattr(routes, "EntertainmentHelpMenuApplication", factory)
    return app.test_client(), menu, factory


def _login(client, admin="test-admin"):
    with client.session_transaction() as session:
        session["admin_id"] = admin
        session["_csrf_token"] = CSRF_TOKEN


def _post(client, path, payload):
    return client.post(path, json=payload, headers={"X-CSRF-Token": CSRF_TOKEN})


def _assert_api_error(response, message, status=400):
    assert response.status_code == status
    body = response.get_json()
    assert body["success"] is False
    assert message in body["error"]


def test_page_requires_login_and_renders_toggles_preview_and_nav(menu_client):
    client, menu, factory = menu_client
    assert client.get("/entertainment_menu").status_code == 302
    factory.assert_not_called()
    _login(client)
    menu.set_visibility(["hitokoto"], visible=False)
    body = client.get("/entertainment_menu").get_data(as_text=True)
    assert "5 个分组" in body and "33 个条目" in body and "已隐藏 1" in body
    assert 'data-key="hitokoto"' in body and 'data-key="hitokoto" checked' not in body
    assert 'data-key="today_wife" checked' in body
    assert "展示 9/10" in body
    assert "- 随机一言" not in body and "- 今日老婆" in body
    assert "/api/entertainment_menu/visibility" in body and "/api/entertainment_menu/reset" in body
    assert 'href="/entertainment_menu"' in body and "娱乐菜单" in body
    assert 'class="fun-menu-alert"' not in body


def test_post_requires_login_csrf_and_admin(menu_client):
    client, menu, factory = menu_client
    for path in ("/api/entertainment_menu/visibility", "/api/entertainment_menu/reset"):
        _assert_api_error(client.post(path, json={}), "未登录", 401)
    _login(client)
    for path in ("/api/entertainment_menu/visibility", "/api/entertainment_menu/reset"):
        _assert_api_error(client.post(path, json={}), "CSRF", 403)
    _login(client, "not-admin")
    for path in ("/api/entertainment_menu/visibility", "/api/entertainment_menu/reset"):
        _assert_api_error(_post(client, path, {}), "未登录", 401)
    factory.assert_not_called()
    assert not menu.repository.path.exists()


def test_visibility_api_persists_and_chat_reads_new_state(menu_client):
    client, menu, _ = menu_client
    _login(client)
    response = _post(client, "/api/entertainment_menu/visibility", {"keys": ["answer_book", "answer_book", "steam_plus_one"], "visible": False})
    assert response.status_code == 200
    assert response.get_json() == {"success": True, "keys": ["answer_book", "steam_plus_one"], "visible": False, "count": 2}
    fresh = EntertainmentHelpMenuApplication(EntertainmentHelpMenuRepository(menu.repository.path))
    assert "- 答案之书" not in fresh.chat_view().text
    assert "- Steam喜加一" not in fresh.chat_view().text
    response = _post(client, "/api/entertainment_menu/visibility", {"keys": ["answer_book"], "visible": True})
    assert response.get_json()["count"] == 1
    assert fresh.hidden_keys() == frozenset({"steam_plus_one"})


@pytest.mark.parametrize("payload,message", [
    (["bad"], "JSON 必须是对象"),
    ({}, "非空字符串数组"),
    ({"keys": "hitokoto", "visible": False}, "非空字符串数组"),
    ({"keys": [], "visible": False}, "非空字符串数组"),
    ({"keys": ["hitokoto", 1], "visible": False}, "非空字符串数组"),
    ({"keys": ["hitokoto", " "], "visible": False}, "非空字符串数组"),
    ({"keys": ["hitokoto"]}, "布尔值"),
    ({"keys": ["hitokoto"], "visible": "false"}, "布尔值"),
    ({"keys": ["hitokoto"], "visible": 0}, "布尔值"),
    ({"keys": ["hitokoto", "nope"], "visible": False}, "未登记的娱乐帮助条目：nope"),
    ({"keys": ["hitokoto"], "visible": False, "section": "daily"}, "不支持的参数"),
])
def test_visibility_api_strict_validation_keeps_state(menu_client, payload, message):
    client, menu, _ = menu_client
    _login(client)
    menu.set_visibility(["kfc_copywriting"], visible=False)
    before = menu.repository.path.read_bytes()
    _assert_api_error(_post(client, "/api/entertainment_menu/visibility", payload), message)
    assert menu.repository.path.read_bytes() == before


def test_reset_api_validation_and_restore(menu_client):
    client, menu, _ = menu_client
    _login(client)
    menu.set_visibility(["kfc_copywriting", "hitokoto"], visible=False)
    _assert_api_error(_post(client, "/api/entertainment_menu/reset", {"hidden": []}), "不支持的参数")
    _assert_api_error(_post(client, "/api/entertainment_menu/reset", ["x"]), "JSON 必须是对象")
    assert menu.hidden_keys() == frozenset({"kfc_copywriting", "hitokoto"})
    response = _post(client, "/api/entertainment_menu/reset", {})
    assert response.get_json() == {"success": True, "hidden": []}
    assert menu.hidden_keys() == frozenset()


def test_corrupt_config_is_reported_and_reset_rebuilds_it(menu_client):
    client, menu, _ = menu_client
    _login(client)
    menu.repository.path.write_text("{broken", encoding="utf-8")
    body = client.get("/entertainment_menu").get_data(as_text=True)
    assert 'class="fun-menu-alert"' in body and "无法读取" in body
    assert "已隐藏 0" in body
    _assert_api_error(_post(client, "/api/entertainment_menu/visibility", {"keys": ["hitokoto"], "visible": False}), "无法读取或保存", 500)
    assert menu.repository.path.read_text(encoding="utf-8") == "{broken"
    assert _post(client, "/api/entertainment_menu/reset", {}).get_json()["success"] is True
    assert menu.hidden_keys() == frozenset()


def test_persistence_failure_is_explicit_and_keeps_previous_state(menu_client):
    client, menu, _ = menu_client
    _login(client)
    menu.set_visibility(["hitokoto"], visible=False)
    before = menu.repository.path.read_bytes()
    with patch.object(menu.repository, "write_hidden", side_effect=OSError("injected disk failure")):
        _assert_api_error(_post(client, "/api/entertainment_menu/visibility", {"keys": ["kfc_copywriting"], "visible": False}), "无法读取或保存", 500)
        _assert_api_error(_post(client, "/api/entertainment_menu/reset", {}), "无法读取或保存", 500)
    assert menu.repository.path.read_bytes() == before
