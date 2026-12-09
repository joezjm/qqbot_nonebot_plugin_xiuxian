"""活动奖励目录：六来源档位 + 本人状态（只读）。

`rewards_text()` 必须与旧 `build_activity_rewards_text()` 逐字相等（配置口径），
个人状态因此走新增的 `reward_catalog_text(user_id)`。
CI 只跑 `unittest discover`，所以用 `unittest.TestCase`。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_event_receipts,
    apply_activity_state_schema,
)
from nonebot_plugin_xiuxian_2.features.activity.read_model_application import (
    ActivityReadModelApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from nonebot_plugin_xiuxian_2.features.activity import service

ENDED_STAGE = {
    "key": "open",
    "name": "攻坚期",
    "stage_type": "boss",
    "start_time": "2026-09-01",
    "end_time": "2026-10-01",
    "features": ["sign"],
    "multiplier": 1.5,
    "rewards": [{"key": "r1", "name": "阶段礼", "reward": "灵石x100"}],
}
ACTIVE_STAGE = {
    "key": "live",
    "name": "正式期",
    "stage_type": "open",
    "start_time": "0",
    "end_time": "无限",
    "features": ["sign", "task"],
    "multiplier": 1.0,
}
RANK = {
    "boards": [{"key": "sign", "label": "签到榜", "source": "sign", "limit": 10}],
    "rewards": [
        {
            "board": "sign",
            "rank_min": 1,
            "rank_max": 1,
            "key": "champion",
            "name": "榜首",
            "reward": "灵石x1000",
        }
    ],
}


class ActivityRewardCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        self.config = activity_config._migrate_config(
            activity_config._load_default_config()
        )[0]
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            apply_activity_event_receipts(uow)
            uow.execute(
                "INSERT INTO activity_user(user_id,sign_days,total_sign_days,last_sign_date) "
                "VALUES('user-1',4,9,'2026-10-05')"
            )
            self.activity_key = activity_config._activity_config_key(self.config)
            task = service.get_activity_tasks(self.config, "daily")[0]
            self.first_task = task
            uow.execute(
                "INSERT INTO activity_task_progress(activity_key,user_id,scope_type,scope_key,"
                "task_key,progress,target,claimed) VALUES(?,?,?,?,?,?,?,0)",
                (
                    self.activity_key,
                    "user-1",
                    "daily",
                    service._task_scope_key("daily"),
                    task["key"],
                    task["target"],
                    task["target"],
                ),
            )
            uow.execute(
                "INSERT INTO activity_pass_balance(activity_key,user_id,exp,total_exp,level) "
                "VALUES(?,?,0,100,1)",
                (self.activity_key, "user-1"),
            )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _app(self, config=None) -> ActivityReadModelApplication:
        return ActivityReadModelApplication(
            self.database, config_loader=lambda: config or self.config
        )

    # --- 阶段二：目录渲染 -------------------------------------------------


    # --- 阶段三：旧文案不受影响 -------------------------------------------


if __name__ == "__main__":
    unittest.main()
