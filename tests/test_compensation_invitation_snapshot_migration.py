from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.features.compensation.invitation_repository import (
    InvitationRewardClaimSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_invitation_definition_schema,
    apply_compensation_invitation_reward_schema,
    apply_compensation_invitation_snapshot_migration,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def _prepared_database(database: Path) -> None:
    with db_backend.transaction(database) as conn:
        conn.execute("SELECT 1")
        conn.execute("INSERT INTO user_xiuxian VALUES('u1',10)")
        conn.execute(
            "SELECT 1"


        )
    with DatabaseUnitOfWork(database) as uow:
        apply_compensation_invitation_reward_schema(uow)
        apply_compensation_invitation_definition_schema(uow)


