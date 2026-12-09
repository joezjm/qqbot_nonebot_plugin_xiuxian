from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.entertainment.repository import EntertainmentRepository
from tests.entertainment_newapi_fixtures import migrate_newapi_state


class EntertainmentBindRepositoryTests(unittest.TestCase):
    def test_bind_commits_account_and_ledger_together_and_replays(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            accounts_dir = root / "bindings"
            history_dir = root / "history"
            accounts_dir.mkdir()
            history_dir.mkdir()
            (accounts_dir / "u.json").write_text("[]", encoding="utf-8")
            database = root / "game.db"
            migrate_newapi_state(database, accounts_dir, history_dir)
            repository = EntertainmentRepository(database)

            first = repository.bind_account(
                "bind-1",
                "u",
                mode="token",
                api_user_id="123",
                secret="private-token",
                base_url="https://api.test",
            )
            replay = repository.bind_account(
                "bind-1",
                "u",
                mode="token",
                api_user_id="123",
                secret="private-token",
                base_url="https://api.test",
            )

            targets = repository.resolve_checkin_targets("u", "").targets
            self.assertEqual(first.status, "applied")
            self.assertTrue(replay.replayed)
            self.assertEqual(len(targets), 1)
            self.assertEqual(targets[0].secret, "private-token")
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                ledger = uow.query_one(
                    "SELECT request_hash,result_json FROM operation_ledger WHERE operation_id='bind-1'"
                )
            self.assertNotIn("private-token", ledger["request_hash"])
            self.assertNotIn("private-token", ledger["result_json"])


if __name__ == "__main__":
    unittest.main()
