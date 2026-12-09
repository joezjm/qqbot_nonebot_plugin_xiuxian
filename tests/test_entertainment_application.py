from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.entertainment.application import EntertainmentApplication
from tests.entertainment_newapi_fixtures import migrate_newapi_state


class EntertainmentApplicationTest(unittest.TestCase):
    def _application(self, directory: Path, accounts: list[dict]):
        accounts_dir = directory / "bindings"
        history_dir = directory / "history"
        accounts_dir.mkdir()
        history_dir.mkdir()
        source = accounts_dir / "u.json"
        source.write_text(json.dumps(accounts), encoding="utf-8")
        database = directory / "game.db"
        migrate_newapi_state(database, accounts_dir, history_dir)
        return EntertainmentApplication(database), source


    def test_execute_is_idempotent_for_the_shared_application_executor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app, _ = self._application(Path(directory), [])
            first = app.execute(operation_id="op-1", user_id="u")
            second = app.execute(operation_id="op-1", user_id="u")
            self.assertEqual(first.operation_id, second.operation_id)
            self.assertTrue(second.replayed)


if __name__ == "__main__":
    unittest.main()
