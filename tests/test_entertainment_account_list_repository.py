from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.entertainment.newapi_policy import MAX_INFO_TARGETS
from nonebot_plugin_xiuxian_2.features.entertainment.repository import EntertainmentRepository
from tests.entertainment_newapi_fixtures import migrate_newapi_state


def _state(root: Path, accounts: list[dict], history: list[dict] | None = None):
    accounts_dir = root / "bindings"
    history_dir = root / "history"
    accounts_dir.mkdir()
    history_dir.mkdir()
    (accounts_dir / "123.json").write_text(json.dumps(accounts), encoding="utf-8")
    if history is not None:
        (history_dir / "123.json").write_text(json.dumps(history), encoding="utf-8")
    database = root / "game.db"
    migrate_newapi_state(database, accounts_dir, history_dir)
    return database, accounts_dir, history_dir


class EntertainmentAccountListRepositoryTests(unittest.TestCase):


    def test_history_keeps_three_rows_and_never_stores_url_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            database, _, _ = _state(root, [])
            repository = EntertainmentRepository(database)
            for index in range(5):
                repository.append_checkin_history(
                    "123",
                    account_index=index + 1,
                    api_user_id="123",
                    base_url_stored="https://user:password@one.test/path?token=private#fragment",
                    summary=f"result-{index}",
                )

            rows = repository.list_checkin_history("123")

            self.assertEqual([row["summary"] for row in rows], ["result-4", "result-3", "result-2"])
            self.assertEqual(rows[0]["base_url"], "https://one.test/path")
            self.assertNotIn("password", repr(rows))
            self.assertNotIn("private", repr(rows))


if __name__ == "__main__":
    unittest.main()
