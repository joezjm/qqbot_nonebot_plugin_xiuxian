from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.adapters.web.app import create_app
from nonebot_plugin_xiuxian_2.bootstrap import build_runtime_context
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.features.sign_in.migrations import apply_sign_in
from nonebot_plugin_xiuxian_2.features.sign_in.web import blueprint


class SignInAdapterTests(unittest.TestCase):
    def test_post_requires_csrf_and_returns_uniform_response(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app = Flask(__name__)
            app.secret_key = "test"
            app.register_blueprint(blueprint(SignInApplication(Path(directory) / "game.db"), permission=lambda _: True))
            with app.test_client() as client:
                response = client.post("/api/v1/sign-in", json={"user_id": "u"})
                self.assertEqual(response.status_code, 403)
                self.assertFalse(response.json["ok"])
                token = client.get("/api/v1/csrf")
                self.assertEqual(token.status_code, 404)

    def test_validation_error_is_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app = Flask(__name__)
            app.secret_key = "test"
            app.register_blueprint(blueprint(SignInApplication(Path(directory) / "game.db"), permission=lambda _: True))
            with app.test_client() as client:
                with client.session_transaction() as session:
                    session["_csrf_token"] = "token"
                response = client.post(
                    "/api/v1/sign-in",
                    headers={"X-CSRF-Token": "token"},
                    json={"user_id": "", "operation_id": "op"},
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json["error"]["code"], "validation_error")


if __name__ == "__main__":
    unittest.main()
