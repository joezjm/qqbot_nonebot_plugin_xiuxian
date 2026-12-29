"""玩家网页端原因码。文案统一在 ``core/player_reasons.REASONS``，QQ 回复、失效页与接口共用。"""

PLAYER_WEB_PRIVATE_ONLY = "player_web_private_only"
PLAYER_WEB_IMPERSONATING = "player_web_impersonating"
PLAYER_WEB_DISABLED = "player_web_disabled"
PLAYER_WEB_NOT_CONFIGURED = "player_web_not_configured"
PLAYER_WEB_CONFIG_INVALID = "player_web_config_invalid"
PLAYER_WEB_NOT_IN_MOBILE_QQ = "player_web_not_in_mobile_qq"
PLAYER_WEB_TICKET_INVALID = "player_web_ticket_invalid"
PLAYER_WEB_TICKET_EXPIRED = "player_web_ticket_expired"
PLAYER_WEB_CHARACTER_MISSING = "player_web_character_missing"
PLAYER_WEB_READ_ONLY = "player_web_read_only"
PLAYER_WEB_RATE_LIMITED = "player_web_rate_limited"
PLAYER_WEB_DATA_UNAVAILABLE = "player_web_data_unavailable"
PLAYER_WEB_BUSY = "player_web_busy"
PLAYER_WEB_NOT_FOUND = "player_web_not_found"

PLAYER_WEB_REASON_CODES = (
    PLAYER_WEB_PRIVATE_ONLY,
    PLAYER_WEB_IMPERSONATING,
    PLAYER_WEB_DISABLED,
    PLAYER_WEB_NOT_CONFIGURED,
    PLAYER_WEB_CONFIG_INVALID,
    PLAYER_WEB_NOT_IN_MOBILE_QQ,
    PLAYER_WEB_TICKET_INVALID,
    PLAYER_WEB_TICKET_EXPIRED,
    PLAYER_WEB_CHARACTER_MISSING,
    PLAYER_WEB_READ_ONLY,
    PLAYER_WEB_RATE_LIMITED,
    PLAYER_WEB_DATA_UNAVAILABLE,
    PLAYER_WEB_BUSY,
    PLAYER_WEB_NOT_FOUND,
)

__all__ = [name for name in dir() if name.startswith("PLAYER_WEB_")]
