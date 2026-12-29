"""玩家端“我的名次”读取（技术方案 7.4）。

- 与 QQ 同一 SQL：``manager.get_exp_and_stone_ranks(user_id)``；
- 玩家端独立 ``threading.BoundedSemaphore(1)`` 串行扫描，不占 QQ 侧 ``run_exact_rank_read`` 的 2 个名额；
- 进程内按 ``user_id`` 缓存 60 秒（上限 4096 条、LRU），返回 ``as_of`` 供页面注明“1 分钟内更新”；
- 2 秒拿不到信号量或扫描失败时返回不可用结果（两个名次为 ``None``），调用方其余字段照常。
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

from .application import user_tag

logger = logging.getLogger(__name__)

RANK_CACHE_SECONDS = 60
RANK_CACHE_CAPACITY = 4096
RANK_WAIT_SECONDS = 2.0


@dataclass(frozen=True)
class PlayerRank:
    exp_rank: int | None
    stone_rank: int | None
    as_of: int | None

    @property
    def available(self) -> bool:
        return self.exp_rank is not None and self.stone_rank is not None


UNAVAILABLE_RANK = PlayerRank(None, None, None)


def _default_manager():
    from ...infrastructure.database.game_storage import XiuxianDateManage

    return XiuxianDateManage()


class PlayerRankReader:
    def __init__(
        self,
        manager_factory: Callable[[], object] = _default_manager,
        *,
        clock: Callable[[], float] = time.time,
        ttl: int = RANK_CACHE_SECONDS,
        capacity: int = RANK_CACHE_CAPACITY,
        wait_seconds: float = RANK_WAIT_SECONDS,
    ) -> None:
        self._manager_factory = manager_factory
        self._clock = clock
        self._ttl = int(ttl)
        self._capacity = max(1, int(capacity))
        self._wait_seconds = float(wait_seconds)
        self._slot = threading.BoundedSemaphore(1)
        self._cache: OrderedDict[str, PlayerRank] = OrderedDict()
        self._cache_lock = threading.Lock()

    def _cached(self, key: str, now: float) -> PlayerRank | None:
        with self._cache_lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            if now - entry.as_of >= self._ttl:
                del self._cache[key]
                return None
            self._cache.move_to_end(key)
            return entry

    def _store(self, key: str, entry: PlayerRank) -> None:
        with self._cache_lock:
            self._cache[key] = entry
            self._cache.move_to_end(key)
            while len(self._cache) > self._capacity:
                self._cache.popitem(last=False)

    def read(self, user_id) -> PlayerRank:
        key = str(user_id)
        cached = self._cached(key, self._clock())
        if cached is not None:
            return cached
        if not self._slot.acquire(timeout=self._wait_seconds):
            logger.warning("玩家端排名读取繁忙 reason=player_web_rank_busy user=%s", user_tag(key))
            return UNAVAILABLE_RANK
        try:
            cached = self._cached(key, self._clock())
            if cached is not None:
                return cached
            started = self._clock()
            try:
                rank = self._manager_factory().get_exp_and_stone_ranks(key)
            except Exception:
                logger.exception("玩家端排名读取失败 reason=player_web_rank_failed user=%s", user_tag(key))
                return UNAVAILABLE_RANK
        finally:
            self._slot.release()
        if not rank:
            return UNAVAILABLE_RANK
        entry = PlayerRank(int(rank[0]), int(rank[1]), int(started))
        self._store(key, entry)
        return entry

    def clear(self) -> None:
        with self._cache_lock:
            self._cache.clear()
