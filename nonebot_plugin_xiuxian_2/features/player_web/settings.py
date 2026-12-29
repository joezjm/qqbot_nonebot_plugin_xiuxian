"""玩家网页端配置快照：运行配置（XiuConfig）与部署配置（公网访问地址）的校验。

启动时读取一次，得到不可变的 ``PlayerWebSettings``；运行期不重读。值不合法时只记录
具体问题（``problems``），由调用方拒绝签发票据并在日志 / 管理端显示，不影响机器人启动。
本模块不导入任何框架，便于在启动、指令、管理端和测试中共用。
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urlsplit

from .reasons import PLAYER_WEB_CONFIG_INVALID, PLAYER_WEB_DISABLED, PLAYER_WEB_NOT_CONFIGURED

LANDINGS = ("home", "daily", "rank", "backpack", "train", "breakthrough")
DEFAULT_LANDING = "home"

PUBLIC_BASE_URL_ENV = "XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5889
DEFAULT_TRUSTED_PROXIES = ("127.0.0.1",)
DEFAULT_VIEW_TICKET_TTL = 86400
VIEW_TICKET_TTL_MIN = 300
VIEW_TICKET_TTL_MAX = 86400
DEFAULT_MAX_CONCURRENT_READS = 2
MAX_CONCURRENT_READS_MIN = 1
MAX_CONCURRENT_READS_MAX = 4

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off", ""}
_DOMAIN_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class PlayerWebSettings:
    enabled: bool
    host: str
    port: int
    trusted_proxies: tuple[str, ...]
    view_ticket_ttl: int
    max_concurrent_reads: int
    public_base_url: str
    public_base_url_error: str | None
    problems: tuple[tuple[str, str], ...]
    dev_mode: bool = False

    def issue_rejection(self) -> str | None:
        """签发票据前的配置判定：可签发返回 ``None``，否则返回具体原因码。"""
        if not self.enabled:
            return PLAYER_WEB_DISABLED
        if self.problems:
            return PLAYER_WEB_CONFIG_INVALID
        if not self.public_base_url or self.public_base_url_error:
            return PLAYER_WEB_NOT_CONFIGURED
        return None

    def can_listen(self) -> bool:
        """玩家端是否应监听端口：开启且运行配置合法（公网地址不影响监听）。"""
        return self.enabled and not self.problems

    def cookie_secure(self) -> bool:
        """查看 Cookie 是否带 ``Secure``：生产始终带；本地调试模式下只有 https 地址才带。"""
        return not self.dev_mode or self.public_base_url.startswith("https://")


def normalize_landing(value: Any) -> str:
    text = str(value or "").strip()
    return text if text in LANDINGS else DEFAULT_LANDING


def validate_public_base_url(value: Any, *, allow_local: bool = False) -> tuple[str, str | None]:
    """校验公网访问地址，返回 ``(规范化后的地址, 错误说明)``；空值返回 ``("", None)``。

    规则：``https://域名[:端口]``，不带路径（末尾 ``/`` 会去掉）、查询串、``#`` 和账号；
    不接受 ``localhost``、内网 / 回环 / 链路本地等非公网 IP。
    ``allow_local``（本地调试模式）额外接受 ``http://``、``localhost`` 与任意 IP，其余规则不变。
    """
    text = str(value or "").strip()
    if not text:
        return "", None
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return "", "公网访问地址不能包含空白或控制字符"
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        return "", "公网访问地址格式不正确"
    scheme = parts.scheme.lower()
    if scheme not in (("https", "http") if allow_local else ("https",)):
        return "", "公网访问地址必须以 http:// 或 https:// 开头" if allow_local else "公网访问地址必须以 https:// 开头"
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        return "", "公网访问地址不能包含账号或密码"
    if parts.path not in ("", "/"):
        return "", "公网访问地址不能带路径"
    if parts.query or "?" in text:
        return "", "公网访问地址不能带查询串"
    if parts.fragment or "#" in text:
        return "", "公网访问地址不能带 #"
    host = (parts.hostname or "").lower()
    if not host:
        return "", "公网访问地址缺少域名"
    if not allow_local and (host == "localhost" or host.endswith(".localhost")):
        return "", "公网访问地址不能使用 localhost"
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        if not allow_local and not address.is_global:
            return "", "公网访问地址不能使用内网或本机 IP"
        host_text = f"[{host}]" if address.version == 6 else host
    else:
        labels = host.split(".")
        if len(host) > 253 or len(labels) < 2 or not all(_DOMAIN_LABEL.match(label) for label in labels):
            return "", "公网访问地址的域名不正确"
        host_text = host
    if port is not None and not 1 <= port <= 65535:
        return "", "公网访问地址的端口不正确"
    netloc = host_text if port in (None, 443 if scheme == "https" else 80) else f"{host_text}:{port}"
    return f"{scheme}://{netloc}", None


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    text = str(value).strip().lower()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if number != int(number):
        return None
    return int(number)


def _as_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _read(config: Any, name: str, default: Any) -> Any:
    if isinstance(config, Mapping):
        return config.get(name, default)
    return getattr(config, name, default)


def load_player_web_settings(
    config: Any = None,
    *,
    public_base_url: Any = "",
    pool_size: int | None = None,
    admin_web_port: int | None = None,
) -> PlayerWebSettings:
    """读取并校验一次配置；``config`` 缺省时读取 ``XiuConfig()``。

    ``public_base_url`` 由启动方从 ``.env`` / 环境变量解析后传入；``pool_size`` 缺省取
    ``XIUXIAN_MYSQL_POOL_SIZE``；``admin_web_port`` 用于检查与管理面板端口冲突。
    """
    if config is None:
        from ...infrastructure.config.main import XiuConfig

        config = XiuConfig()
    if pool_size is None:
        from ...infrastructure.database.mysql_settings import pool_size as configured_pool_size

        pool_size = configured_pool_size()
    problems: list[tuple[str, str]] = []

    enabled = _as_bool(_read(config, "player_web_enabled", False))
    if enabled is None:
        problems.append(("player_web_enabled", "总开关必须是 True 或 False"))
        enabled = False

    dev_mode = _as_bool(_read(config, "player_web_dev_mode", False))
    if dev_mode is None:
        problems.append(("player_web_dev_mode", "本地调试模式必须是 True 或 False"))
        dev_mode = False

    host = str(_read(config, "player_web_host", DEFAULT_HOST) or "").strip()
    if not host or any(ch.isspace() for ch in host):
        problems.append(("player_web_host", "监听地址不能为空或包含空白"))
        host = DEFAULT_HOST

    port = _as_int(_read(config, "player_web_port", DEFAULT_PORT))
    if port is None or not 1 <= port <= 65535:
        problems.append(("player_web_port", "监听端口必须是 1–65535 的整数"))
        port = DEFAULT_PORT
    elif admin_web_port is not None and port == int(admin_web_port):
        problems.append(("player_web_port", f"监听端口不能与管理面板端口 {admin_web_port} 相同"))

    proxies: list[str] = []
    for item in _as_list(_read(config, "player_web_trusted_proxies", list(DEFAULT_TRUSTED_PROXIES))):
        try:
            proxies.append(str(ipaddress.ip_network(item, strict=False)))
        except ValueError:
            problems.append(("player_web_trusted_proxies", f"可信代理 {item!r} 不是 IP 或网段"))

    ttl = _as_int(_read(config, "player_web_view_ticket_ttl", DEFAULT_VIEW_TICKET_TTL))
    if ttl is None or not VIEW_TICKET_TTL_MIN <= ttl <= VIEW_TICKET_TTL_MAX:
        problems.append(
            ("player_web_view_ticket_ttl", f"票据有效期必须是 {VIEW_TICKET_TTL_MIN}–{VIEW_TICKET_TTL_MAX} 秒的整数")
        )
        ttl = DEFAULT_VIEW_TICKET_TTL

    reads = _as_int(_read(config, "player_web_max_concurrent_reads", DEFAULT_MAX_CONCURRENT_READS))
    reads_ceiling = min(MAX_CONCURRENT_READS_MAX, max(1, int(pool_size) // 2))
    if reads is None or not MAX_CONCURRENT_READS_MIN <= reads <= MAX_CONCURRENT_READS_MAX:
        problems.append(
            (
                "player_web_max_concurrent_reads",
                f"读并发上限必须是 {MAX_CONCURRENT_READS_MIN}–{MAX_CONCURRENT_READS_MAX} 的整数",
            )
        )
        reads = DEFAULT_MAX_CONCURRENT_READS
    elif reads > reads_ceiling:
        problems.append(
            (
                "player_web_max_concurrent_reads",
                f"读并发上限 {reads} 超过数据库连接池（{pool_size}）的一半，最多 {reads_ceiling}",
            )
        )

    url, url_error = validate_public_base_url(public_base_url, allow_local=bool(dev_mode))
    return PlayerWebSettings(
        enabled=bool(enabled),
        host=host,
        port=int(port),
        trusted_proxies=tuple(proxies),
        view_ticket_ttl=int(ttl),
        max_concurrent_reads=int(min(reads, reads_ceiling)),
        public_base_url=url,
        public_base_url_error=url_error,
        problems=tuple(problems),
        dev_mode=bool(dev_mode),
    )


__all__ = [
    "DEFAULT_LANDING",
    "LANDINGS",
    "PUBLIC_BASE_URL_ENV",
    "PlayerWebSettings",
    "load_player_web_settings",
    "normalize_landing",
    "validate_public_base_url",
]
