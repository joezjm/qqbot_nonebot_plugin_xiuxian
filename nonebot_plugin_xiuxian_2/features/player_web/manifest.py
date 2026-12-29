from ...bootstrap.registry import CommandSpec, ConfigSpec, FeatureManifest, JobSpec
from .jobs import CLEANUP_JOB_ID, CLEANUP_SCHEDULE


FEATURE = FeatureManifest(
    key="player_web",
    title="玩家网页端",
    owner="gameplay",
    commands=(CommandSpec("网页", permission="user"),),
    jobs=(
        JobSpec(
            id=CLEANUP_JOB_ID,
            title="清理过期网页票据",
            owner="gameplay",
            schedule=CLEANUP_SCHEDULE,
            concurrency_policy="skip",
            timeout=300,
            idempotency_key="player_web.ticket_cleanup:{scheduled_at}",
        ),
    ),
    config=(
        ConfigSpec("player_web_enabled", "bool", default=False, description="玩家网页端总开关，重启生效"),
        ConfigSpec(
            "player_web_dev_mode",
            "bool",
            default=False,
            description="本地调试模式：允许 http 与本机地址，浏览器可直接打开链接；仅用于本地测试",
        ),
        ConfigSpec("player_web_host", "str", default="127.0.0.1", description="玩家网页端监听地址，重启生效"),
        ConfigSpec("player_web_port", "int", default=5889, description="玩家网页端监听端口，重启生效"),
        ConfigSpec(
            "player_web_trusted_proxies",
            "list[str]",
            default=("127.0.0.1",),
            description="只信任这些来源的 X-Forwarded-For/Proto",
        ),
        ConfigSpec("player_web_view_ticket_ttl", "int", default=86400, description="查阅链接有效期（秒），300–86400"),
        ConfigSpec(
            "player_web_max_concurrent_reads",
            "int",
            default=2,
            description="玩家网页端同时读取上限，1–4 且不超过数据库连接池的一半",
        ),
    ),
    migration_version="player_web.001",
    test_tag="player_web",
)


__all__ = ["FEATURE"]
