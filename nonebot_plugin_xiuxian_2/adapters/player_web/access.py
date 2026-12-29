"""玩家端访问控制：可信代理还原客户端 IP、按 IP 限频、读并发闸门、日志脱敏。"""

from __future__ import annotations

import ipaddress
import re
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Iterable, Iterator

PEER_ENVIRON_KEY = "xiuxian.player_web.peer"
_TOKEN_IN_PATH = re.compile(r"(/v/)[^/?#\s\"]+")


def redact_path(text: str) -> str:
    """把 ``/v/<token>`` 脱敏为 ``/v/***``；其余内容不变。"""
    return _TOKEN_IN_PATH.sub(r"\1***", str(text or ""))


def _address(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(str(value or "").strip().strip("[]"))
    except ValueError:
        return None


class TrustedProxyMiddleware:
    """只在直接对端属于可信代理时采信 ``X-Forwarded-For`` / ``X-Forwarded-Proto``。

    ``X-Forwarded-For`` 从右往左跳过可信代理，取第一个不可信地址为客户端；遇到不合法
    地址即停止，使用已确认的最后一跳。不可信对端发来的转发头一律忽略。
    """

    def __init__(self, app: Any, trusted: Iterable[str]) -> None:
        self.app = app
        self.networks = tuple(ipaddress.ip_network(item, strict=False) for item in trusted)

    def is_trusted(self, value: str) -> bool:
        address = _address(value)
        return address is not None and any(address in network for network in self.networks)

    def __call__(self, environ: dict, start_response: Callable) -> Any:
        peer = str(environ.get("REMOTE_ADDR") or "")
        environ[PEER_ENVIRON_KEY] = peer
        if self.is_trusted(peer):
            client = peer
            hops = [part.strip() for part in str(environ.get("HTTP_X_FORWARDED_FOR") or "").split(",") if part.strip()]
            for hop in reversed(hops):
                if _address(hop) is None:
                    break
                client = hop.strip("[]")
                if not self.is_trusted(hop):
                    break
            environ["REMOTE_ADDR"] = client
            proto = str(environ.get("HTTP_X_FORWARDED_PROTO") or "").split(",")[0].strip().lower()
            if proto in {"http", "https"}:
                environ["wsgi.url_scheme"] = proto
        return self.app(environ, start_response)


class RateLimiter:
    """固定窗口计数，按 ``key`` 独立限频；线程安全，键数有上限。"""

    def __init__(
        self,
        limit: int,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 10000,
    ) -> None:
        self.limit = int(limit)
        self.window = float(window_seconds)
        self.clock = clock
        self.max_keys = int(max_keys)
        self._lock = threading.Lock()
        self._windows: dict[str, tuple[float, int]] = {}

    def _prune(self, now: float) -> None:
        expired = [key for key, (start, _) in self._windows.items() if now - start >= self.window]
        for key in expired:
            del self._windows[key]
        while len(self._windows) >= self.max_keys:
            del self._windows[next(iter(self._windows))]

    def hit(self, key: str) -> tuple[bool, int]:
        """记一次访问，返回 ``(是否放行, 需等待的秒数)``。"""
        now = self.clock()
        with self._lock:
            start, count = self._windows.get(key, (now, 0))
            if now - start >= self.window:
                start, count = now, 0
            if key not in self._windows and len(self._windows) >= self.max_keys:
                self._prune(now)
            if count >= self.limit:
                return False, max(1, int(self.window - (now - start) + 0.999))
            self._windows[key] = (start, count + 1)
            return True, 0


class ReadGateBusy(Exception):
    """读并发已满且在等待时间内没有排到。"""


class ReadGate:
    """玩家端读并发上限（与机器人共用数据库连接池，不能占满）。"""

    def __init__(self, limit: int, timeout: float = 2.0) -> None:
        self.limit = int(limit)
        self.timeout = float(timeout)
        self._semaphore = threading.BoundedSemaphore(self.limit)

    @contextmanager
    def slot(self) -> Iterator[None]:
        if not self._semaphore.acquire(timeout=self.timeout):
            raise ReadGateBusy()
        try:
            yield
        finally:
            self._semaphore.release()


__all__ = [
    "PEER_ENVIRON_KEY",
    "RateLimiter",
    "ReadGate",
    "ReadGateBusy",
    "TrustedProxyMiddleware",
    "redact_path",
]
