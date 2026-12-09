from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.entertainment.repository import EntertainmentRepository
from tests.entertainment_newapi_fixtures import migrate_newapi_state


def _repository(root: Path) -> EntertainmentRepository:
    accounts_dir = root / "bindings"
    history_dir = root / "history"
    accounts_dir.mkdir()
    history_dir.mkdir()
    (accounts_dir / "u.json").write_text(
        json.dumps(
            [
                {"api_user_id": "11", "auto_checkin": False, "secret": "hidden", "base_url": "https://one.test"},
                {"api_user_id": "22", "auto_checkin": True, "secret": "hidden2", "base_url": "https://two.test"},
            ]
        ),
        encoding="utf-8",
    )
    database = root / "game.db"
    migrate_newapi_state(database, accounts_dir, history_dir)
    return EntertainmentRepository(database)


class EntertainmentAutoCheckinRepositoryTests(unittest.TestCase):
    pass