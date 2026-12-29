"""玩家网页端数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field

TICKET_KIND_VIEW = "view"


@dataclass(frozen=True)
class ViewTicket:
    """库中的一张查阅票据；明文令牌不在这里出现，只有摘要。"""

    token_hash: str
    kind: str
    user_id: str
    landing: str
    expires_at: int
    created_at: int


@dataclass(frozen=True)
class IssueResult:
    """签发结果。``reason`` 为 ``None`` 表示成功；链接含明文令牌，不进 ``repr``。"""

    reason: str | None
    url: str = field(default="", repr=False)
    expires_in: int = 0
    reused: bool = False

    @property
    def ok(self) -> bool:
        return self.reason is None


@dataclass(frozen=True)
class ResolveResult:
    """票据解析结果。``reason`` 为 ``None`` 表示有效。"""

    reason: str | None
    user_id: str = ""
    landing: str = ""
    expires_at: int = 0
    expires_in: int = 0

    @property
    def ok(self) -> bool:
        return self.reason is None


__all__ = ["IssueResult", "ResolveResult", "TICKET_KIND_VIEW", "ViewTicket"]
