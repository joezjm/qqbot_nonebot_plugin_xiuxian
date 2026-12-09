from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tower.migrations import apply_tower_state
from nonebot_plugin_xiuxian_2.features.tower.state_application import TowerStateApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class FixedClock:
    def __init__(self, now=datetime(2026, 7, 14, 20, 0, tzinfo=timezone.utc)):
        self._now = now

    def now(self):
        return self._now


def test_tower_limit_defaults_to_feature_state_application():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/tower_limit.py').read_text(encoding="utf-8")

    assert "TowerStateApplication" in source
    assert "TowerStateService" not in source
    assert "state_application.get(user_id)" in source


def test_feature_tower_state_path_uses_uow_clock_and_migration_owned_schema():
    root = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2"
    repository = (root / "features" / "tower" / "state_repository.py").read_text(encoding="utf-8")
    application = (root / "features" / "tower" / "state_application.py").read_text(encoding="utf-8")
    limit = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/tower_limit.py').read_text(encoding="utf-8")

    assert "DatabaseUnitOfWork" in repository
    # Repositories may ask the backend whether a database exists (any backend),
    # but must not open raw driver connections outside the unit of work.
    assert all(token not in repository for token in ("xiuxian_utils", "db_backend.connect", "date.today", "datetime.now", "CREATE TABLE"))
    assert "self.clock.now().date()" in application
    assert "lock=_state_lock" in limit
    assert "TowerStateService" not in limit


def test_tower_global_floor_reset_scheduler_and_admin_entries_have_stable_identity():
    limit = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/tower_limit.py').read_text(encoding="utf-8")
    facade = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/presentation/tower_commands.py').read_text(encoding="utf-8")
    scheduler = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/scheduler/presentation/scheduler_commands.py').read_text(encoding="utf-8")
    admin = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py').read_text(encoding="utf-8")

    assert "PlayerDataManager" not in limit
    assert "update_all_records" not in limit
    assert "await asyncio.to_thread(" in facade
    assert 'f"tower-reset:weekly:{period_key}"' in scheduler
    assert "business_date = _scheduler_business_date()" in scheduler
    assert 'f"tower-reset:admin:{operator_id}:{message_id}"' in admin
    assert "if not result.succeeded:" in admin
