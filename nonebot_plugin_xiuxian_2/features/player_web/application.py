"""玩家网页端应用层：查阅票据的签发、解析与过期清理。

- 签发：配置与伪装检查 → 角色存在 → （帮助按钮）进程内复用缓存 → 生成令牌并插入一行。
- 解析：格式不合法不查库 → 按摘要主键查询 → 过期 → 角色仍存在。
- 只通过 ``PlayerWebTicketRepository``（``DatabaseUnitOfWork``）访问数据库，不碰游戏主连接。
- 明文令牌只在返回值与复用缓存中出现，不写日志。
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import OrderedDict
from typing import Callable

from .reasons import (
    PLAYER_WEB_CHARACTER_MISSING,
    PLAYER_WEB_DISABLED,
    PLAYER_WEB_IMPERSONATING,
    PLAYER_WEB_TICKET_EXPIRED,
    PLAYER_WEB_TICKET_INVALID,
)
from .repository import PlayerWebTicketRepository
from .schemas import TICKET_KIND_VIEW, IssueResult, ResolveResult, ViewTicket
from .settings import PlayerWebSettings, load_player_web_settings, normalize_landing
from .tokens import digest_matches, is_well_formed, new_token, token_digest

logger = logging.getLogger(__name__)

REUSE_CAPACITY = 4096
REUSE_MIN_REMAINING_CAP = 3600
CLEANUP_GRACE_SECONDS = 86400
CLEANUP_BATCH_SIZE = 1000
CLEANUP_MAX_BATCHES = 1000


def user_tag(user_id: str) -> str:
    """日志里的用户摘要：不输出原始 openid。"""
    return hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:10]


class PlayerWebApplication:
    def __init__(
        self,
        settings: PlayerWebSettings | None = None,
        *,
        repository: PlayerWebTicketRepository | None = None,
        clock: Callable[[], float] = time.time,
        token_factory: Callable[[], str] = new_token,
        reuse_capacity: int = REUSE_CAPACITY,
    ) -> None:
        self._settings = settings if settings is not None else load_player_web_settings()
        self._repository = repository if repository is not None else PlayerWebTicketRepository()
        self._clock = clock
        self._token_factory = token_factory
        self._reuse_capacity = max(1, int(reuse_capacity))
        self._reuse: OrderedDict[tuple[str, str], tuple[str, int]] = OrderedDict()
        self._reuse_lock = threading.Lock()

    @property
    def settings(self) -> PlayerWebSettings:
        return self._settings

    @property
    def reuse_min_remaining(self) -> int:
        """复用缓存命中所需的最少剩余秒数：``min(3600, TTL/2)``。"""
        return min(REUSE_MIN_REMAINING_CAP, self._settings.view_ticket_ttl // 2)

    def view_url(self, token: str) -> str:
        return f"{self._settings.public_base_url}/v/{token}"

    def _now(self) -> int:
        return int(self._clock())

    # -- 签发 ----------------------------------------------------------------

    def issue_view_ticket(
        self,
        user_id: str,
        landing: str = "home",
        *,
        reuse: bool = False,
        impersonating: bool = False,
    ) -> IssueResult:
        """签发查阅票据。调用方须已确认是私聊；任一条件不满足返回具体原因码。"""
        if impersonating:
            return IssueResult(PLAYER_WEB_IMPERSONATING)
        rejection = self._settings.issue_rejection()
        if rejection is not None:
            return IssueResult(rejection)
        user_id = str(user_id or "").strip()
        if not user_id or not self._repository.character_exists(user_id):
            return IssueResult(PLAYER_WEB_CHARACTER_MISSING)
        landing = normalize_landing(landing)
        now = self._now()
        if reuse:
            cached = self._reuse_get(user_id, landing, now)
            if cached is not None:
                token, expires_at = cached
                return IssueResult(None, url=self.view_url(token), expires_in=expires_at - now, reused=True)
        token = self._token_factory()
        if not is_well_formed(token):
            raise ValueError("token factory returned a malformed token")
        ttl = self._settings.view_ticket_ttl
        expires_at = now + ttl
        self._repository.insert(
            ViewTicket(
                token_hash=token_digest(token),
                kind=TICKET_KIND_VIEW,
                user_id=user_id,
                landing=landing,
                expires_at=expires_at,
                created_at=now,
            )
        )
        if reuse:
            self._reuse_put(user_id, landing, token, expires_at)
        logger.info(
            "[玩家网页] 签发票据 user=%s landing=%s ttl=%s 来源=%s",
            user_tag(user_id),
            landing,
            ttl,
            "帮助" if reuse else "指令",
        )
        return IssueResult(None, url=self.view_url(token), expires_in=ttl)

    def _reuse_get(self, user_id: str, landing: str, now: int) -> tuple[str, int] | None:
        key = (user_id, landing)
        with self._reuse_lock:
            entry = self._reuse.get(key)
            if entry is None:
                return None
            if entry[1] - now < self.reuse_min_remaining:
                del self._reuse[key]
                return None
            self._reuse.move_to_end(key)
            return entry

    def _reuse_put(self, user_id: str, landing: str, token: str, expires_at: int) -> None:
        key = (user_id, landing)
        with self._reuse_lock:
            self._reuse[key] = (token, int(expires_at))
            self._reuse.move_to_end(key)
            while len(self._reuse) > self._reuse_capacity:
                self._reuse.popitem(last=False)

    def reuse_size(self) -> int:
        with self._reuse_lock:
            return len(self._reuse)

    # -- 解析 ----------------------------------------------------------------

    def resolve_view_ticket(self, token: object) -> ResolveResult:
        if not self._settings.enabled:
            return ResolveResult(PLAYER_WEB_DISABLED)
        if not is_well_formed(token):
            return ResolveResult(PLAYER_WEB_TICKET_INVALID)
        digest = token_digest(str(token))
        ticket, character_exists = self._repository.find(digest)
        if ticket is None or ticket.kind != TICKET_KIND_VIEW or not digest_matches(ticket.token_hash, digest):
            return ResolveResult(PLAYER_WEB_TICKET_INVALID)
        now = self._now()
        if now >= ticket.expires_at:
            return ResolveResult(PLAYER_WEB_TICKET_EXPIRED, user_id=ticket.user_id, expires_at=ticket.expires_at)
        if not character_exists:
            return ResolveResult(PLAYER_WEB_CHARACTER_MISSING, user_id=ticket.user_id, expires_at=ticket.expires_at)
        return ResolveResult(
            None,
            user_id=ticket.user_id,
            landing=normalize_landing(ticket.landing),
            expires_at=ticket.expires_at,
            expires_in=ticket.expires_at - now,
        )

    # -- 清理 ----------------------------------------------------------------

    def cleanup_expired_tickets(self, **kwargs) -> int:
        return cleanup_expired_tickets(self._repository, now=self._now(), **kwargs)


_cleanup_lock = threading.Lock()


def cleanup_expired_tickets(
    repository: PlayerWebTicketRepository,
    *,
    now: int,
    grace: int = CLEANUP_GRACE_SECONDS,
    batch_size: int = CLEANUP_BATCH_SIZE,
    max_batches: int = CLEANUP_MAX_BATCHES,
) -> int:
    """删除过期超过 ``grace`` 秒的票据，分批、每批独立事务；返回删除总行数。

    同一进程内已有清理在跑时直接跳过（返回 0），对应任务的 ``concurrency_policy=skip``。
    """
    if not _cleanup_lock.acquire(blocking=False):
        logger.info("[玩家网页] 清理过期票据：上一轮仍在执行，本轮跳过")
        return 0
    try:
        before = int(now) - int(grace)
        batch_size = max(1, int(batch_size))
        total = 0
        for _ in range(max(1, int(max_batches))):
            deleted = repository.delete_expired_batch(before, batch_size)
            total += deleted
            if deleted < batch_size:
                break
        logger.info("[玩家网页] 清理过期票据 %s 行（过期早于 %s）", total, before)
        return total
    finally:
        _cleanup_lock.release()


__all__ = [
    "CLEANUP_BATCH_SIZE",
    "cleanup_expired_tickets",
    "CLEANUP_GRACE_SECONDS",
    "PlayerWebApplication",
    "REUSE_CAPACITY",
    "user_tag",
]
