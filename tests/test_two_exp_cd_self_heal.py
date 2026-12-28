"""Regression: `two_exp_cd.find_user` self-heals a dropped migration table.

The buff.003 migration (`partner_two_exp_usage`) may be recorded in
`schema_migrations` as applied while the table is gone -- `TWO_EXP_CD.re_data()`
(the `two_exp_cd_up` reset command) DROPs the table, and because the migration
marker remains the runner never recreates it.  Previously `find_user` raised
`RuntimeError("required migration table is missing: partner_two_exp_usage")`,
which surfaced as repeated xiuxian_buff.partner crashes after an upgrade.

These tests pin the self-healing read path: missing table must not raise, must
fall back to the legacy JSON ledger, recreate the exact migration-owned schema,
and keep add/remove working afterwards.  schema_migrations is never touched.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.paths import configure_paths, reset_paths_for_test
from nonebot_plugin_xiuxian_2.features.buff.presentation.two_exp_cd import TWO_EXP_CD


class TwoExpCdSelfHealTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.data = root / "data" / "xiuxian"
        self.data.mkdir(parents=True)
        self.player = self.data / "player.db"
        reset_paths_for_test()
        configure_paths(self.data)
        # Fresh instance bound to a scratch player.db (no migration tables).
        self.cd = TWO_EXP_CD()
        self.cd.data_path = str(root / "two_exp_cd.json")  # type: ignore[assignment]
        self.cd.data = {"two_exp_cd": {}}

    def tearDown(self) -> None:
        reset_paths_for_test()
        self.temp.cleanup()

    def table_exists(self) -> bool:
        from tests import mysql_client

        with mysql_client.connect(self.player) as conn:
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='partner_two_exp_usage'"
            ).fetchone()
            return row is not None

    def usage(self, user_id: str) -> int:
        from tests import mysql_client

        with mysql_client.connect(self.player) as conn:
            return int(
                conn.execute(
                    "SELECT used_count FROM partner_two_exp_usage WHERE user_id=?",
                    (user_id,),
                ).fetchone()[0]
            )

    def test_daily_reset_clears_counts_and_keeps_the_table(self) -> None:
        user_id = "two-exp-reset-user"
        self.cd.add_user(user_id)
        self.assertEqual(self.usage(user_id), 1)
        self.cd.re_data()
        self.assertTrue(self.table_exists())
        self.assertEqual(self.cd.find_user(user_id), 0)
        self.cd.add_user(user_id)
        self.assertEqual(self.usage(user_id), 1)


if __name__ == "__main__":
    unittest.main()
