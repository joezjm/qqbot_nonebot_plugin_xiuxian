from typing import Set

from pydantic.v1 import Field, BaseModel

from . import project_env


class Config(BaseModel):
    disabled_plugins: Set[str] = Field(
        default_factory=set, alias="xiuxian_disabled_plugins"
    )
    priority: int = Field(2, alias="xiuxian_priority")


# 项目配置只读 .env 文件（含维护 CLI 等未启动 driver 的场景），不读进程环境变量。
config = Config.parse_obj(project_env.config_mapping("XIUXIAN_"))
priority = config.priority
