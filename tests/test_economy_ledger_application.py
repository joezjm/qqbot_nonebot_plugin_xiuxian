from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.economy_ledger.application import EconomyLedgerApplication
from nonebot_plugin_xiuxian_2.features.economy_ledger.repository import ECONOMY_LOG_FIELDS
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 10, 8, 12, 30, tzinfo=timezone.utc)


class EconomyLedgerApplicationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "game.db"

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _create_full_schema(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.execute("SELECT 1")
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u1','一号'),('u2','二号'),('u3','三号')")
            uow.execute("INSERT INTO sects VALUES(10,'青云宗'),(20,'玄天宗')")

    def _insert(
        self,
        user_id: str,
        sect_id: int,
        source: str,
        action: str,
        stone_delta: int,
        exp_delta: int,
        item_delta: str,
        created_at: str,
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO economy_log(user_id,sect_id,source,action,stone_delta,exp_delta,"
                "sect_contribution_delta,sect_scale_delta,sect_materials_delta,item_delta,detail,"
                "trace_id,created_at) VALUES(?,?,?,?,?,?,0,0,0,?,'{}','t',?)",
                (user_id, sect_id, source, action, stone_delta, exp_delta, item_delta, created_at),
            )


class EconomyLedgerTimeFilterTest(unittest.TestCase):
    def _filters(self, **args: str) -> dict[str, str]:
        application = EconomyLedgerApplication("unused.db", repository=object(), clock=_Clock())
        return application._filters(args)

    def test_datetime_picker_values_match_the_stored_text_format(self) -> None:
        filters = self._filters(start_time="2026-10-01T08:05", end_time="2026-10-08T23:59:59")
        self.assertEqual(filters["start_time"], "2026-10-01 08:05:00")
        self.assertEqual(filters["end_time"], "2026-10-08 23:59:59")

    def test_typed_values_keep_their_existing_meaning(self) -> None:
        filters = self._filters(start_time="2026-10-01 08:05:09", end_time="2026-10-08")
        self.assertEqual(filters["start_time"], "2026-10-01 08:05:09")
        self.assertEqual(filters["end_time"], "2026-10-08")

    def test_page_renders_native_datetime_pickers(self) -> None:
        from jinja2 import Environment, FileSystemLoader

        templates = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2/adapters/web/templates"
        html = Environment(loader=FileSystemLoader(templates)).get_template("pages/economy_logs.html").render(
            result={"filters": {"start_time": "2026-10-01 08:05:00"}},
            page_links={},
            export_url="",
        )
        self.assertIn('type="datetime-local" step="1" name="start_time" value="2026-10-01T08:05:00"', html)
        self.assertIn('type="datetime-local" step="1" name="end_time" value=""', html)


if __name__ == "__main__":
    unittest.main()
