from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.adapters.web.blueprints.activity_reward import create_blueprint
from nonebot_plugin_xiuxian_2.features.activity_reward.application import ActivityRewardApplication
from nonebot_plugin_xiuxian_2.features.activity_reward.claim_all_application import ActivityClaimAllApplication
from nonebot_plugin_xiuxian_2.features.activity_reward.manifest import FEATURE
from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import apply_activity_claim_all
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


ROOT = Path(__file__).resolve().parents[1]


class ActivityRewardWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _create_schema(self, database: Path | None = None) -> Path:
        database = database or self.database
        with DatabaseUnitOfWork(database) as uow:
            OperationLedger().ensure_schema(uow)
            apply_activity_claim_all(uow)
        return database

    @staticmethod
    def _client(application, *, permission=None):
        web = Flask(__name__)
        web.secret_key = "test"
        web.register_blueprint(
            create_blueprint(
                application=application,
                permission=permission or (lambda required: required == "admin"),
            )
        )
        client = web.test_client()
        with client.session_transaction() as session:
            session["_csrf_token"] = "csrf"
        return client

    @staticmethod
    def _headers(operation_id: str = "claim-1") -> dict[str, str]:
        return {"Idempotency-Key": operation_id, "X-CSRF-Token": "csrf"}

    def _runner_factory(self, calls, runner):
        def factory(user_id):
            self.assertEqual(user_id, "u1")
            return {
                name: (lambda child_id, step=name: runner(step, child_id))
                for name in ActivityClaimAllApplication.step_names()
            }

        return factory

    def test_permission_and_csrf_are_checked_before_claim_or_database_access(self) -> None:
        class Application:
            def __init__(self, database):
                self.database = str(database)

            def claim_all(self, **kwargs):
                raise AssertionError("permission/CSRF failures must not reach the application")

        missing_database = Path(self.temp.name) / "never-created.db"
        client = self._client(Application(missing_database), permission=lambda _required: False)
        denied = client.post(
            "/api/v1/activity/rewards/claim",
            headers=self._headers(),
            json={"user_id": "u1"},
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.get_json()["error"]["code"], "forbidden")
        self.assertFalse(missing_database.exists())

        self._create_schema()
        client = self._client(Application(self.database), permission=lambda required: required == "admin")
        csrf_missing = client.post(
            "/api/v1/activity/rewards/claim",
            headers={"Idempotency-Key": "csrf-claim"},
            json={"user_id": "u1"},
        )
        self.assertEqual(csrf_missing.status_code, 403)
        self.assertEqual(csrf_missing.get_json()["error"]["code"], "csrf_failed")

    def test_invalid_target_and_operation_are_rejected_before_claim(self) -> None:
        self._create_schema()
        calls = []
        app = ActivityRewardApplication(
            self.database,
            runners_factory=self._runner_factory(calls, lambda *_: (False, "none")),
        )
        client = self._client(app)

        missing_user = client.post(
            "/api/v1/activity/rewards/claim",
            headers=self._headers(),
            json={"user_id": " "},
        )
        missing_key = client.post(
            "/api/v1/activity/rewards/claim",
            headers={"X-CSRF-Token": "csrf"},
            json={"user_id": "u1"},
        )
        self.assertEqual(missing_user.status_code, 400)
        self.assertEqual(missing_user.get_json()["error"]["code"], "validation_error")
        self.assertEqual(missing_key.status_code, 400)
        self.assertEqual(calls, [])


    def test_manifest_and_activity_panel_expose_only_the_admin_claim_workflow(self) -> None:
        route = next(route for route in FEATURE.routes if route.path == "/api/v1/activity/rewards/claim")
        self.assertEqual(route.permission, "admin")
        template = (ROOT / "nonebot_plugin_xiuxian_2/adapters/web/templates/pages/admin.html").read_text(encoding="utf-8")
        script = (ROOT / "nonebot_plugin_xiuxian_2/adapters/web/static/pages/admin.js").read_text(encoding="utf-8")
        self.assertIn('data-action="activity-claim" disabled', template)
        self.assertIn("/api/v1/activity/rewards/claim", script)
        self.assertIn("pendingActivityClaim.operationId", script)
        self.assertIn("pendingActivityClaim.userId !== activityUserId.value.trim()", script)
        self.assertIn("error.code === 'retryable_failure'", script)
        self.assertIn("activityClaim.disabled = !userSelected", script)
        self.assertIn("activityUserId.disabled = busy", script)
        self.assertIn("activityView.disabled = busy", script)
        self.assertIn("await refreshActivityState(message)", script)
        self.assertIn("refreshActivityState", script)


if __name__ == "__main__":
    unittest.main()
