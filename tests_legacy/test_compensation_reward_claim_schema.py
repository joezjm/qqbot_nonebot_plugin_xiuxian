from __future__ import annotations

import tempfile
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.compensation.migrations import (
    apply_compensation_reward_claim_schema,
)
from nonebot_plugin_xiuxian_2.features.compensation.reward_claim_repository import (
    CompensationRewardClaimSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations
from scripts.check_full_refactor_progress import _slice_status


def test_compensation_claim_schema_is_registered_as_followup_legacy_migration():
    versions = [migration.version for migration in build_migrations()]
    assert "legacy.compensation.001" in versions
    assert "legacy.compensation.002" in versions
    assert "legacy.compensation.003" in versions
    assert "legacy.compensation.004" in versions
    assert "legacy.compensation.005" in versions
    assert "legacy.compensation.006" in versions
    assert "legacy.compensation.007" in versions
    assert versions == sorted(set(versions))


