"""查阅票据令牌：生成、格式校验与摘要。

明文令牌只出现在发给玩家的链接、``pw_view`` Cookie 和进程内复用缓存里；库里只存
``sha256`` 十六进制摘要。格式不合法的令牌直接判无效，不查库。
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

TOKEN_BYTES = 32
TOKEN_LENGTH = 43
_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def is_well_formed(token: object) -> bool:
    return isinstance(token, str) and _TOKEN_PATTERN.fullmatch(token) is not None


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def digest_matches(stored: object, expected: str) -> bool:
    return isinstance(stored, str) and hmac.compare_digest(stored.encode("ascii", "replace"), expected.encode("ascii"))


__all__ = ["TOKEN_LENGTH", "digest_matches", "is_well_formed", "new_token", "token_digest"]
