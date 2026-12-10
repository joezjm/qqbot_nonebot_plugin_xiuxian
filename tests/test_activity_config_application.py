from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.activity.config_application import (
    ActivityConfigApplication,
)
from nonebot_plugin_xiuxian_2.features.activity.config_repository import (
    ActivityConfigSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from nonebot_plugin_xiuxian_2.features.activity.config_event_service import (
    ActivityConfigEventService,
)


class ActivityConfigApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.initial = activity_config._migrate_config(
            activity_config._load_default_config()
        )[0]
        self.initial["enabled"] = False
        self.initial.setdefault("extensions", {}).setdefault(
            "activity_pass", {}
        )["enabled"] = False
        for activity in self.initial.get("gameplay_activities") or []:
            if isinstance(activity, dict):
                activity["enabled"] = False

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_readonly_projection_uses_json_store_without_rewriting_source(self) -> None:
        projection = self.root / "projection.json"
        with patch.object(activity_config, "CONFIG_PATH", projection):
            self.assertEqual(activity_config._load_default_config(), activity_config._load_config_projection_readonly())
            self.assertFalse(projection.exists())
            for payload in (b'{invalid', b'[]', b'\xff', json.dumps(self.initial).encode("utf-8")):
                with self.subTest(payload=payload[:10]):
                    projection.write_bytes(payload)
                    result = activity_config._load_config_projection_readonly()
                    expected = self.initial if payload.startswith(b'{"') else activity_config._load_default_config()
                    self.assertEqual(activity_config._migrate_config(expected)[0], result)
                    self.assertEqual(payload, projection.read_bytes())
                    self.assertEqual([projection], list(self.root.iterdir()))

    def _application(self, database: Path, projection_writer=None):
        event_service = ActivityConfigEventService(database)
        repository = ActivityConfigSqlRepository(
            database,
            event_service=event_service,
            config_loader=lambda: copy.deepcopy(self.initial),
            projection_writer=projection_writer,
        )
        return ActivityConfigApplication(repository), repository


    def test_duplicate_replay_repairs_projection_after_commit_failure(self) -> None:
        database = self.root / "activity.db"
        projections = []

        def write_projection(config):
            if not projections:
                projections.append("failed")
                raise OSError("projection unavailable")
            projections.append(copy.deepcopy(config))

        application, repository = self._application(database, write_projection)
        with self.assertRaisesRegex(OSError, "projection unavailable"):
            application.set_enabled(
                operation_id="toggle-open-1",
                enabled=True,
                target="签到",
                operator_id="admin-1",
            )

        self.assertTrue(repository.read().config["enabled"])
        result = application.set_enabled(
            operation_id="toggle-open-1",
            enabled=True,
            target="签到",
            operator_id="admin-1",
        )
        self.assertEqual("已开启签到活动", result)
        self.assertTrue(projections[-1]["enabled"])


    def test_conflict_and_stale_revision_do_not_write_projection(self) -> None:
        database = self.root / "activity.db"
        projections = []
        application, repository = self._application(
            database, lambda config: projections.append(copy.deepcopy(config))
        )
        application.set_enabled(
            operation_id="toggle-1",
            enabled=True,
            target="签到",
            operator_id="admin-1",
        )
        self.assertEqual(1, len(projections))

        conflict = application.set_enabled(
            operation_id="toggle-1",
            enabled=False,
            target="签到",
            operator_id="admin-1",
        )
        self.assertEqual("同一消息事件不能用于不同的活动配置操作", conflict)
        self.assertEqual(1, len(projections))

        stale = repository.replace(
            "toggle-stale",
            {"action": "toggle", "enabled": False, "operator_id": "admin-1", "target": ""},
            0,
            {"enabled": False},
        )
        self.assertEqual("state_changed", stale.status)
        self.assertEqual(1, len(projections))
