from __future__ import annotations

import tempfile
import unittest
from tests import mysql_client
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.admin_data_application import (
    ActivityAdminDataApplication,
)
from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_event_receipts,
    apply_activity_state_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.read_model_repository import (
    ActivityReadModelSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from nonebot_plugin_xiuxian_2.features.activity import activity_rules
from nonebot_plugin_xiuxian_2.features.activity import service
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import (
    process_read_cache,
)
from nonebot_plugin_xiuxian_2.adapters.web.server import app
from nonebot_plugin_xiuxian_2.adapters.web import activity as web_activity
from nonebot_plugin_xiuxian_2.adapters.web import core as web_core


class ActivityAdminDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.maxDiff = None
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        self.config = activity_config._migrate_config(
            activity_config._load_default_config()
        )[0]
        self.config["template_key"] = "festival_sign"
        self.config["start_time"] = "2026-10-01 00:00:00"
        self.config["gameplay_activities"] = [
            {"key": "points", "name": "积分活动", "type": "event_points", "enabled": True},
            {"key": "words", "name": "集字活动", "type": "collect_words", "enabled": True},
            {"key": "boss", "name": "首领活动", "type": "activity_boss", "enabled": True},
        ]
        self.config["daily_tasks"] = [
            {"key": "daily_sign", "name": "每日签到", "target": 1, "events": ["sign_in"]}
        ]
        self.config["weekly_tasks"] = []
        self.config.setdefault("extensions", {})["activity_pass"] = {
            "enabled": True,
            "level_exp": 100,
            "max_level": 12,
            "catchup_enabled": True,
            "catchup_start_day": 1,
            "catchup_level_gap": 1,
            "catchup_multiplier": 1.5,
        }

        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            apply_activity_event_receipts(uow)
            uow.execute(
                "INSERT INTO user_xiuxian(user_id,user_name) VALUES('user-0001','測試修士')"
            )
            uow.execute(
                "INSERT INTO activity_user(user_id,sign_days,total_sign_days,last_sign_date) "
                "VALUES('user-0001',4,9,'2026-10-05')"
            )
            uow.execute(
                "INSERT INTO activity_sign_log(user_id,sign_date,day_index) VALUES('user-0001','2026-10-06',4)"
            )
            uow.execute(
                "INSERT INTO activity_point_balance(activity_key,user_id,points,total_points) "
                "VALUES('points','user-0001',80,120)"
            )
            uow.execute(
                "INSERT INTO activity_point_purchase(activity_key,user_id,item_key,count) "
                "VALUES('points','user-0001','potion',2)"
            )
            uow.execute(
                "INSERT INTO activity_collect_inventory(activity_key,user_id,word_char,count) "
                "VALUES('words','user-0001','甲',3)"
            )
            uow.execute(
                "INSERT INTO activity_collect_claim(activity_key,user_id,phrase,count) "
                "VALUES('words','user-0001','甲乙',1)"
            )
            uow.execute(
                "INSERT INTO activity_collect_pity_state(activity_key,user_id,event_key,miss_count) "
                "VALUES('words','user-0001','work',5)"
            )
            uow.execute(
                "INSERT INTO activity_collect_drop_log(activity_key,user_id,event_key,word_char,create_time) "
                "VALUES('words','user-0001','work','甲','2026-10-06 10:00:00')"
            )
            uow.execute(
                "INSERT INTO activity_boss_state(activity_key,hp_left,max_hp) VALUES('boss',800,1000)"
            )
            uow.execute(
                "INSERT INTO activity_boss_damage(activity_key,user_id,total_damage) "
                "VALUES('boss','user-0001',200)"
            )
            uow.execute(
                "INSERT INTO activity_item_inventory(activity_key,user_id,item_id,count) "
                "VALUES('boss','user-0001','firework',2)"
            )
            uow.execute(
                "INSERT INTO activity_boss_fight_log(activity_key,user_id,damage,fight_date,source) "
                "VALUES('boss','user-0001',200,'2026-10-06','item')"
            )
            uow.execute(
                "INSERT INTO activity_boss_milestone(activity_key,milestone_key) VALUES('boss','one')"
            )
            task = activity_rules.get_activity_tasks(self.config)[0]
            uow.execute(
                "INSERT INTO activity_task_progress(activity_key,user_id,scope_type,scope_key,task_key,"
                "progress,target,claimed) VALUES(?,?,?,?,?,?,?,0)",
                (
                    activity_config._activity_config_key(self.config),
                    "user-0001",
                    "daily",
                    activity_rules._task_scope_key("daily"),
                    task["key"],
                    1,
                    1,
                ),
            )
            uow.execute(
                "INSERT INTO activity_pass_balance(activity_key,user_id,exp,total_exp,level) "
                "VALUES(?, 'user-0001',50,250,2)",
                (activity_config._activity_config_key(self.config),),
            )
            uow.execute(
                "INSERT INTO activity_pass_reward_claim(activity_key,user_id,level) VALUES(?, 'user-0001',1)",
                (activity_config._activity_config_key(self.config),),
            )

        self.application = ActivityAdminDataApplication(
            self.database,
            config_loader=lambda: self.config,
            today_provider=lambda: "2026-10-06",
            timestamp_provider=lambda: "2026-10-06 12:00:00",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _config_patches(self):
        return (
            patch.object(activity_config, "activity_state", return_value=(True, "")),
            patch.object(
                activity_config,
                "activity_runtime_state",
                return_value={"ok": True, "features": ["sign", "task", "pass", "points", "collect", "boss"]},
            ),
            patch.object(service, "activity_state", return_value=(True, "")),
            patch.object(
                service,
                "activity_runtime_state",
                return_value={"ok": True, "features": ["sign", "task", "pass", "points", "collect", "boss"]},
            ),
            patch.object(activity_rules, "get_gameplay_activities", return_value=self.config["gameplay_activities"]),
            patch.object(service, "get_gameplay_activities", return_value=self.config["gameplay_activities"]),
        )


if __name__ == "__main__":
    unittest.main()
