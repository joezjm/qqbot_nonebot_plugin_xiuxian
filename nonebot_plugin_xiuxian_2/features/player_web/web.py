"""管理面板中的部署配置接口（路由在 ``adapters/web/player_web_deploy_routes.py``）。

玩家端自身的 HTTP 接口位于独立端口的 ``adapters/player_web``，不挂在管理面板上。
"""

ROUTES = ()
LEGACY_ROUTES = (
    ("GET", "/api/player-web/deploy-config", "PlayerWebDeployConfigApplication.get"),
    ("POST", "/api/player-web/deploy-config", "PlayerWebDeployConfigApplication.save"),
    ("GET", "/api/player-web/restart-capability", "PlayerWebDeployConfigApplication.restart_capability"),
    ("POST", "/api/player-web/restart", "PlayerWebDeployConfigApplication.restart"),
)

__all__ = ["LEGACY_ROUTES", "ROUTES"]
