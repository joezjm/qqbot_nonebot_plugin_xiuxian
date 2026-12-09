from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from nonebot_plugin_xiuxian_2.features.activity import service as activity_service
from nonebot_plugin_xiuxian_2.features.activity.config_event_service import (
    ActivityConfigEventService,
)
from nonebot_plugin_xiuxian_2.features.activity.config_application import (
    ActivityConfigApplication,
)
from nonebot_plugin_xiuxian_2.features.activity.config_repository import (
    ActivityConfigSqlRepository,
)
from nonebot_plugin_xiuxian_2.adapters.web.server import app
from nonebot_plugin_xiuxian_2.adapters.web import activity as web_activity
from nonebot_plugin_xiuxian_2.adapters.web import core as web_core
from tests.test_db_backend import db_backend


class ActivityConfigEventServiceTests(unittest.TestCase):
    def test_activity_config_defers_event_service_construction(self) -> None:
        self.assertIsNone(activity_config._activity_config_event_service_instance)

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "activity.db"
        self.service = ActivityConfigEventService(self.database)
        self.base_config = {
            "enabled": True,
            "name": "节日活动",
            "gameplay_activities": [
                {
                    "key": "collect",
                    "name": "集字",
                    "type": "collect_words",
                    "enabled": True,
                },
                {
                    "key": "points",
                    "name": "积分",
                    "type": "event_points",
                    "enabled": True,
                },
            ],
            "extensions": {"activity_pass": {"enabled": True}},
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


    def test_regular_config_read_with_missing_state_is_read_only(self) -> None:
        config_path = Path(self.temp.name) / "missing" / "activity_config.json"
        database = Path(self.temp.name) / "missing" / "activity.db"
        service = ActivityConfigEventService(database)
        with (
            patch.object(activity_config, "CONFIG_PATH", config_path),
            patch.object(activity_config, "_activity_config_event_service", return_value=service),
        ):
            config = activity_config.load_config()

        self.assertEqual(config["template_type"], "festival_sign")
        self.assertFalse(database.exists())
        self.assertFalse(config_path.parent.exists())


    def test_production_sources_have_no_direct_config_write_bypass(self) -> None:
        root = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2"
        config_source = (root / "features/activity/presentation/activity_config.py").read_text(
            encoding="utf-8"
        )
        service_source = (root / "features/activity/service.py").read_text(
            encoding="utf-8"
        )
        activity_config_application_source = (
            Path(__file__).parents[1]
            / "nonebot_plugin_xiuxian_2/features/activity/config_application.py"
        ).read_text(encoding="utf-8")
        command_source = (root / "features/activity/presentation/activity_commands.py").read_text(
            encoding="utf-8"
        )
        web_source = (root / "adapters/web/activity.py").read_text(encoding="utf-8")
        template_source = (root / "adapters/web/panel_templates/activity.html").read_text(
            encoding="utf-8"
        )

        self.assertIn("_activity_config_event_service().load_or_import(", config_source)
        self.assertIn("_activity_config_event_service().replace(", config_source)
        self.assertIn("_activity_config_event_service_instance = None", config_source)
        self.assertIn("def _activity_config_event_service(", config_source)
        self.assertNotIn("activity_config_event_service.replace(", config_source)
        self.assertIn("expected_revision=state.revision", service_source)
        self.assertIn('operation_id=_activity_operation_id(event, "config-open"', command_source)
        self.assertIn("def read(self) -> ActivityConfigState:", activity_config_application_source)
        self.assertIn("def replace(", activity_config_application_source)
        self.assertIn("_activity_config_application().read()", web_source)
        self.assertIn("_activity_config_application().replace(", web_source)
        self.assertNotIn("save_activity_config", web_source)
        self.assertIn("expected_revision=expected_revision", web_source)
        self.assertIn("expected_revision: activityConfigRevision", template_source)

    def test_web_post_passes_operation_revision_and_operator(self) -> None:
        app.config.update(TESTING=True, SECRET_KEY="activity-config-test")
        client = app.test_client()
        with client.session_transaction() as session:
            session["admin_id"] = "admin-1"
            session["_csrf_token"] = "csrf-token"

        captured = {}

        def replace(**kwargs):
            captured.update(kwargs)
            config = kwargs["config"]
            return SimpleNamespace(
                status="applied",
                succeeded=True,
                revision=4,
                config=config,
                result_text="活动配置已保存",
            )

        normalized = {
            **self.base_config,
            "daily_rewards": [{"day": 1, "reward": "灵石x1"}],
        }
        with (
            patch.object(web_core, "ADMIN_IDS", {"admin-1"}),
            patch.object(web_activity, "_normalize_activity_config", return_value=normalized),
            patch.object(
                web_activity,
                "_activity_config_application",
                return_value=SimpleNamespace(replace=replace),
            ),
            patch.object(web_activity, "activity_state", return_value=(True, "")),
            patch.object(web_activity, "activity_runtime_state", return_value={}),
        ):
            response = client.post(
                "/api/activity/config",
                json={
                    "config": normalized,
                    "operation_id": "activity-config-web:request-1",
                    "expected_revision": 3,
                },
                headers={"X-CSRF-Token": "csrf-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["config_revision"], 4)
        self.assertEqual(captured["operation_id"], "activity-config-web:request-1")
        self.assertEqual(captured["expected_revision"], 3)
        self.assertEqual(captured["operator_id"], "admin-1")


    def test_web_config_post_requires_csrf_before_application(self) -> None:
        app.config.update(TESTING=True, SECRET_KEY="activity-config-test")
        client = app.test_client()
        with client.session_transaction() as session:
            session["admin_id"] = "admin-1"
            session["_csrf_token"] = "csrf-token"

        application = SimpleNamespace(replace=lambda **_kwargs: self.fail("application called"))
        with (
            patch.object(web_core, "ADMIN_IDS", {"admin-1"}),
            patch.object(web_activity, "_activity_config_application", return_value=application),
        ):
            missing = client.post("/api/activity/config", json={"operation_id": "missing-csrf"})
            wrong = client.post(
                "/api/activity/config",
                json={"operation_id": "wrong-csrf"},
                headers={"X-CSRF-Token": "wrong"},
            )

        self.assertEqual(missing.status_code, 403)
        self.assertEqual(wrong.status_code, 403)

    def test_static_template_routes_remain_read_only(self) -> None:
        app.config.update(TESTING=True, SECRET_KEY="activity-config-test")
        client = app.test_client()
        with client.session_transaction() as session:
            session["admin_id"] = "admin-1"

        with patch.object(web_core, "ADMIN_IDS", {"admin-1"}):
            activity = client.get("/api/activity/template/festival_sign")
            gameplay = client.get("/api/activity/gameplay-template/duanwu_collect_words")
            missing = client.get("/api/activity/template/not-a-template")

        self.assertEqual(activity.status_code, 200)
        self.assertTrue(activity.get_json()["success"])
        self.assertEqual(gameplay.status_code, 200)
        self.assertTrue(gameplay.get_json()["success"])
        self.assertFalse(missing.get_json()["success"])


if __name__ == "__main__":
    unittest.main()
