from __future__ import annotations

import asyncio
import threading
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from nonebot.drivers import Request
from nonebot.exception import ActionFailed, ApiNotAvailable, NetworkError
from nonebot.log import logger as default_logger

GROUP_GONE_CODE = 40011028
"""官方接口：群或用户已注销。"""


@dataclass(frozen=True)
class QQGroupInfo:
    """一次群基本信息查询的结果；失败也缓存，保留具体原因。"""

    group_id: str
    ok: bool
    group_name: str = ""
    member_num: int | None = None
    finger_memo: str = ""
    class_text: str = ""
    tags: tuple[str, ...] = ()
    reason: str = ""
    code: int | None = None
    fetched_at: float = 0.0
    expires_at: float = 0.0

    def to_payload(self) -> dict[str, Any]:
        return {
            "group_id": self.group_id,
            "ok": self.ok,
            "group_name": self.group_name,
            "group_member_num": self.member_num,
            "group_finger_memo": self.finger_memo,
            "group_class_text": self.class_text,
            "group_tags": list(self.tags),
            "reason": self.reason,
            "code": self.code,
        }


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _tags(value: Any) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    tags = []
    for item in value:
        if isinstance(item, Mapping):
            item = item.get("name") or item.get("tag_name") or item.get("text")
        text = _text(item)
        if text:
            tags.append(text)
    return tuple(tags)


def parse_group_info(group_id: str, data: Any, *, fetched_at: float, expires_at: float) -> QQGroupInfo:
    if isinstance(data, Mapping) and "group_openid" not in data and isinstance(data.get("data"), Mapping):
        data = data["data"]
    if not isinstance(data, Mapping):
        raise ValueError("群信息响应不是对象")
    return QQGroupInfo(
        group_id=group_id,
        ok=True,
        group_name=_text(data.get("group_name")),
        member_num=_optional_int(data.get("group_member_num")),
        finger_memo=_text(data.get("group_finger_memo")),
        class_text=_text(data.get("group_class_text")),
        tags=_tags(data.get("group_tags")),
        fetched_at=fetched_at,
        expires_at=expires_at,
    )


async def request_group_info(bot: Any, group_id: str) -> Any:
    """GET /v2/groups/{group_openid}/info，复用适配器自身的鉴权与 401 刷新。

    运行时 ``nb run`` 先加载 pip 版 QQ 适配器，vendor 里的 Bot 方法不会生效，
    因此这里只依赖 pip 与 vendor 都有的 ``adapter.get_api_base`` 和 ``Bot._request``。
    """
    request = Request(
        "GET",
        bot.adapter.get_api_base().joinpath("v2", "groups", group_id, "info"),
    )
    return await bot._request(request)


class _Throttle:
    """跨线程/事件循环的全局请求间隔，保证整体不超过接口 QPS。"""

    def __init__(self, interval: float, clock: Callable[[], float]) -> None:
        self._interval = max(0.0, float(interval))
        self._clock = clock
        self._lock = threading.Lock()
        self._next_at = 0.0

    def reserve(self) -> float:
        with self._lock:
            now = self._clock()
            at = max(now, self._next_at)
            self._next_at = at + self._interval
            return at - now


class QQGroupInfoDirectory:
    """QQ 官方群基本信息的进程内缓存。

    读取缓存永不发请求；只有 ``refresh`` 会调用 ``bot.get_group_info``，
    并按全局间隔节流、按群去重在途请求。失败结果按原因短期缓存，避免反复打接口。
    """

    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Any] = asyncio.sleep,
        ok_ttl: float = 1800.0,
        error_ttl: float = 600.0,
        gone_ttl: float = 86400.0,
        rate_limited_ttl: float = 60.0,
        min_interval: float = 1 / 25,
        concurrency: int = 5,
        max_entries: int = 4096,
        logger: Any = None,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self._ok_ttl = ok_ttl
        self._error_ttl = error_ttl
        self._gone_ttl = gone_ttl
        self._rate_limited_ttl = rate_limited_ttl
        self._concurrency = max(1, int(concurrency))
        self._max_entries = max(1, int(max_entries))
        self._logger = logger or default_logger
        self._throttle = _Throttle(min_interval, clock)
        self._lock = threading.Lock()
        self._entries: dict[str, QQGroupInfo] = {}
        self._inflight: set[str] = set()

    @staticmethod
    def _normalize_ids(group_ids: Iterable[Any]) -> list[str]:
        seen: dict[str, None] = {}
        for value in group_ids:
            text = _text(value)
            if text:
                seen.setdefault(text, None)
        return list(seen)

    def get(self, group_id: Any) -> QQGroupInfo | None:
        with self._lock:
            return self._entries.get(_text(group_id))

    def snapshot(self, group_ids: Iterable[Any]) -> dict[str, QQGroupInfo]:
        ids = self._normalize_ids(group_ids)
        with self._lock:
            return {gid: self._entries[gid] for gid in ids if gid in self._entries}

    def is_due(self, group_id: Any) -> bool:
        entry = self.get(group_id)
        return entry is None or self._clock() >= entry.expires_at

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._inflight.clear()

    async def refresh(
        self, bot: Any, group_ids: Iterable[Any], *, force: bool = False
    ) -> dict[str, QQGroupInfo]:
        ids = self._normalize_ids(group_ids)
        now = self._clock()
        claimed: list[str] = []
        with self._lock:
            for gid in ids:
                if gid in self._inflight:
                    continue
                entry = self._entries.get(gid)
                if force or entry is None or now >= entry.expires_at:
                    self._inflight.add(gid)
                    claimed.append(gid)

        semaphore = asyncio.Semaphore(self._concurrency)

        async def fetch_one(gid: str) -> None:
            async with semaphore:
                delay = self._throttle.reserve()
                if delay > 0:
                    await self._sleep(delay)
                entry = await self._fetch(bot, gid)
                self._store(entry)

        try:
            await asyncio.gather(*(fetch_one(gid) for gid in claimed))
        finally:
            with self._lock:
                self._inflight.difference_update(claimed)
        return self.snapshot(ids)

    def _store(self, entry: QQGroupInfo) -> None:
        with self._lock:
            self._entries[entry.group_id] = entry
            overflow = len(self._entries) - self._max_entries
            if overflow > 0:
                oldest = sorted(self._entries.values(), key=lambda item: item.expires_at)
                for item in oldest[:overflow]:
                    self._entries.pop(item.group_id, None)

    async def _fetch(self, bot: Any, group_id: str) -> QQGroupInfo:
        try:
            data = await request_group_info(bot, group_id)
        except Exception as exc:
            return self._failure(group_id, exc)
        now = self._clock()
        try:
            return parse_group_info(group_id, data, fetched_at=now, expires_at=now + self._ok_ttl)
        except ValueError as exc:
            self._logger.warning(f"QQ 群信息响应格式无效 group={group_id}: {exc}")
            return self._failed(group_id, "群信息响应格式无效", None, self._error_ttl)

    def _failed(self, group_id: str, reason: str, code: int | None, ttl: float) -> QQGroupInfo:
        now = self._clock()
        return QQGroupInfo(
            group_id=group_id,
            ok=False,
            reason=reason,
            code=code,
            fetched_at=now,
            expires_at=now + ttl,
        )

    def _failure(self, group_id: str, exc: Exception) -> QQGroupInfo:
        if isinstance(exc, ApiNotAvailable):
            return self._failed(group_id, "群信息接口不可用（HTTP 404/405）", None, self._gone_ttl)
        if isinstance(exc, ActionFailed):
            code = _optional_int(getattr(exc, "code", None))
            status = _optional_int(getattr(exc, "status_code", None))
            message = _text(getattr(exc, "message", None))
            if code == GROUP_GONE_CODE:
                return self._failed(group_id, f"群已注销或不可用（{code}）", code, self._gone_ttl)
            if status == 429:
                return self._failed(group_id, "群信息接口限流，稍后自动重试", code, self._rate_limited_ttl)
            detail = ", ".join(
                part for part in (f"code={code}" if code is not None else "", f"HTTP {status}" if status else "") if part
            )
            reason = message or "群信息接口拒绝请求"
            if detail:
                reason = f"{reason}（{detail}）"
            self._logger.warning(f"QQ 群信息查询被拒绝 group={group_id}: {reason}")
            return self._failed(group_id, reason, code, self._error_ttl)
        if isinstance(exc, NetworkError):
            self._logger.warning(f"QQ 群信息查询网络错误 group={group_id}: {exc!r}")
            return self._failed(group_id, "群信息接口网络错误，稍后自动重试", None, self._error_ttl)
        locator = uuid.uuid4().hex[:8]
        self._logger.opt(exception=exc).error(f"QQ 群信息查询异常 group={group_id} 定位号={locator}")
        return self._failed(group_id, f"群信息查询异常，定位号 {locator}", None, self._error_ttl)


qq_group_info_directory = QQGroupInfoDirectory()
