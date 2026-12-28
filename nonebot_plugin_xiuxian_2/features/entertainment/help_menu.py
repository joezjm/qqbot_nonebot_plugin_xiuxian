"""娱乐帮助菜单：默认条目定义、展示配置持久化与渲染。

只控制「娱乐帮助」里展示哪些条目，不影响指令本身是否可用；
指令启用/禁用仍由指令管理（command_disable.json）负责。
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from nonebot.log import logger

from ...infrastructure.filesystem import atomic_write
from ...paths import get_paths


MENU_TITLE = "**娱乐帮助**"
EMPTY_MENU_TEXT = "当前没有可展示的娱乐指令。"
GAMES_HELP_KEY = "games_help"


@dataclass(frozen=True)
class HelpMenuItem:
    key: str
    text: str
    detail: str = ""


@dataclass(frozen=True)
class HelpMenuSection:
    key: str
    title: str
    items: tuple[HelpMenuItem, ...]


@dataclass(frozen=True)
class HelpMenuButton:
    label: str
    command: str
    item_key: str


@dataclass(frozen=True)
class HelpMenuView:
    text: str
    footer: str
    buttons: tuple[tuple[str, str], ...]


DEFAULT_SECTIONS: tuple[HelpMenuSection, ...] = (
    HelpMenuSection("daily", "日常趣味", (
        HelpMenuItem("today_wife", "今日老婆"),
        HelpMenuItem("today_superpower", "今日超能力"),
        HelpMenuItem("answer_book", "答案之书"),
        HelpMenuItem("tiangou_diary", "舔狗日记"),
        HelpMenuItem("hitokoto", "随机一言"),
        HelpMenuItem("history_today", "历史上的今天"),
        HelpMenuItem("kfc_copywriting", "肯德基文案"),
        HelpMenuItem("random_duanzi", "搞笑段子"),
        HelpMenuItem("ruozhiba_qa", "弱智吧问答"),
        HelpMenuItem("brainteasers", "脑筋急转弯"),
    )),
    HelpMenuSection("media", "图片与资讯", (
        HelpMenuItem("daily_bing", "每日Bing图"),
        HelpMenuItem("moyu_calendar", "摸鱼日报"),
        HelpMenuItem("cat_picture", "随机猫猫 / 猫猫说 / 猫猫帮助"),
        HelpMenuItem("anime_reaction", "随机二次元 / 随机猫娘 / 抱抱 / 贴贴 / 摸摸"),
        HelpMenuItem("bangumi", "番剧（Bangumi）"),
        HelpMenuItem(
            "bangumi_calendar",
            "今日番剧 / 番剧周表（别名：每日番剧、番剧日历、每周番剧、番剧总表）",
        ),
        HelpMenuItem("random_anime_box", "番剧盲盒 / 随机番剧"),
        HelpMenuItem("pokemon_box", "宝可梦盲盒 / 宝可梦图鉴"),
        HelpMenuItem("hot_rank_image", "热榜图片"),
        HelpMenuItem("world_60s", "60S读世界"),
        HelpMenuItem("daily_60s_image", "每日60S图片"),
    )),
    HelpMenuSection("audio_video", "音视频", (
        HelpMenuItem("random_music", "随机点歌"),
        HelpMenuItem("random_voice", "随机语音"),
        HelpMenuItem("music_help", "点歌帮助"),
        HelpMenuItem("random_girl_video", "随机小姐姐"),
        HelpMenuItem("random_hakimi", "哈基米"),
    )),
    HelpMenuSection("other", "其他", (
        HelpMenuItem("steam_plus_one", "Steam喜加一"),
        HelpMenuItem(
            "newapi",
            "NewAPI",
            "newapi帮助 / newapi绑定 / newapi查看 / newapi签到 / newapi签到历史 / "
            "newapi自动签到 / newapi信息 / newapi删除",
        ),
        HelpMenuItem(
            "webdav",
            "WebDAV",
            "webdav帮助 / webdav查看 / webdav列表 / webdav信息 / webdav链接 / webdav文件；"
            "绑定和删除仅管理员可用",
        ),
        HelpMenuItem("media_parse_link", "链接解析（视频解析 / 解析链接）"),
        HelpMenuItem("media_auto_parse", "发含分享链接的消息可自动解析"),
    )),
    HelpMenuSection("games", "小游戏", (
        HelpMenuItem(GAMES_HELP_KEY, "小游戏帮助"),
        HelpMenuItem("games_detail_help", "五子棋帮助 / 扫雷帮助 / 十点半帮助 / 猜数字帮助 / 猜数谜帮助"),
    )),
)


DEFAULT_BUTTONS: tuple[HelpMenuButton, ...] = (
    HelpMenuButton("舔狗日记", "舔狗日记", "tiangou_diary"),
    HelpMenuButton("答案之书", "答案之书", "answer_book"),
    HelpMenuButton("摸鱼日报", "摸鱼日报", "moyu_calendar"),
    HelpMenuButton("猫猫", "随机猫猫", "cat_picture"),
    HelpMenuButton("二次元", "二次元帮助", "anime_reaction"),
    HelpMenuButton("宝可梦", "宝可梦盲盒", "pokemon_box"),
    HelpMenuButton("番剧盲盒", "番剧盲盒", "random_anime_box"),
    HelpMenuButton("今日番剧", "今日番剧", "bangumi_calendar"),
    HelpMenuButton("WebDAV", "webdav帮助", "webdav"),
    HelpMenuButton("链接解析", "链接解析", "media_parse_link"),
    HelpMenuButton("NewAPI", "newapi帮助", "newapi"),
    HelpMenuButton("小游戏", "小游戏帮助", GAMES_HELP_KEY),
    HelpMenuButton("点歌", "点歌帮助", "music_help"),
)


class HelpMenuConfigError(ValueError):
    """持久化的菜单配置无法解析。"""


class EntertainmentHelpMenuRepository:
    """`{"version": 1, "hidden": [item_key, ...]}`，缺文件视为全部展示。"""

    _locks: dict[Path, threading.Lock] = {}
    _locks_guard = threading.Lock()

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()

    def lock(self) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(self.path, threading.Lock())

    def read_hidden(self) -> frozenset[str]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return frozenset()
        try:
            document = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HelpMenuConfigError(f"娱乐帮助菜单配置不是合法 JSON：{exc}") from exc
        if not isinstance(document, dict):
            raise HelpMenuConfigError("娱乐帮助菜单配置必须是 JSON 对象")
        hidden = document.get("hidden", [])
        if not isinstance(hidden, list) or any(not isinstance(key, str) for key in hidden):
            raise HelpMenuConfigError("娱乐帮助菜单配置 hidden 必须是字符串数组")
        return frozenset(key.strip() for key in hidden if key.strip())

    def write_hidden(self, hidden: Iterable[str]) -> None:
        document = {"version": 1, "hidden": sorted(set(hidden))}
        atomic_write(
            self.path,
            (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        )


def default_menu_path() -> Path:
    return get_paths().data / "entertainment_help_menu.json"


class EntertainmentHelpMenuApplication:
    def __init__(
        self,
        repository: EntertainmentHelpMenuRepository | None = None,
        *,
        sections: tuple[HelpMenuSection, ...] = DEFAULT_SECTIONS,
        buttons: tuple[HelpMenuButton, ...] = DEFAULT_BUTTONS,
    ) -> None:
        self.repository = repository or EntertainmentHelpMenuRepository(default_menu_path())
        self.sections = sections
        self.buttons = buttons
        self._items = {item.key: item for section in sections for item in section.items}

    def known_keys(self) -> frozenset[str]:
        return frozenset(self._items)

    def hidden_keys(self) -> frozenset[str]:
        """读取当前隐藏条目；配置损坏时抛 HelpMenuConfigError，读失败抛 OSError。"""
        return self.repository.read_hidden() & self.known_keys()

    def sections_view(self, hidden: frozenset[str]) -> list[dict[str, Any]]:
        rows = []
        for section in self.sections:
            items = [
                {
                    "key": item.key,
                    "text": item.text,
                    "detail": item.detail,
                    "visible": item.key not in hidden,
                }
                for item in section.items
            ]
            rows.append({
                "key": section.key,
                "title": section.title,
                "items": items,
                "total": len(items),
                "visible_count": sum(1 for item in items if item["visible"]),
            })
        return rows

    def set_visibility(self, keys: list[str], *, visible: bool) -> list[str]:
        """整批校验后一次写入；未知条目抛 ValueError 且不改动配置。"""
        normalized = list(dict.fromkeys(key.strip() for key in keys))
        unknown = [key for key in normalized if key not in self._items]
        if unknown:
            raise ValueError("未登记的娱乐帮助条目：" + "、".join(unknown))
        with self.repository.lock():
            hidden = set(self.hidden_keys())
            if visible:
                hidden.difference_update(normalized)
            else:
                hidden.update(normalized)
            self.repository.write_hidden(hidden)
        return normalized

    def reset(self) -> None:
        with self.repository.lock():
            self.repository.write_hidden(())

    def render(self, hidden: frozenset[str]) -> HelpMenuView:
        blocks = []
        for section in self.sections:
            lines = []
            for item in section.items:
                if item.key in hidden:
                    continue
                lines.append(f"- {item.text}")
                if item.detail:
                    lines.append(f"> {item.detail}")
            if lines:
                blocks.append("\n".join([f"**{section.title}**", *lines]))
        text = "\n\n".join([MENU_TITLE, *(blocks or [EMPTY_MENU_TEXT])])
        footer = "翻页：娱乐帮助 页码"
        if GAMES_HELP_KEY not in hidden:
            footer += "；小游戏详见「小游戏帮助」"
        footer += "。"
        buttons = tuple(
            (button.label, button.command)
            for button in self.buttons
            if button.item_key not in hidden
        )
        return HelpMenuView(text=text, footer=footer, buttons=buttons)

    def chat_view(self) -> HelpMenuView:
        """聊天侧渲染：配置损坏或读失败时记录错误并展示默认完整菜单。"""
        try:
            hidden = self.hidden_keys()
        except (OSError, HelpMenuConfigError) as exc:
            logger.opt(exception=exc).error(
                "娱乐帮助菜单配置读取失败，已按默认完整菜单展示：{}", self.repository.path
            )
            hidden = frozenset()
        return self.render(hidden)


__all__ = [
    "DEFAULT_BUTTONS",
    "DEFAULT_SECTIONS",
    "EntertainmentHelpMenuApplication",
    "EntertainmentHelpMenuRepository",
    "HelpMenuConfigError",
    "HelpMenuView",
    "default_menu_path",
]
