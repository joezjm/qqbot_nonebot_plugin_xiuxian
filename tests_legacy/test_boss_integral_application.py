import ast
from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.boss.integral_application import BossIntegralApplication


def _create_schema(database: Path) -> None:
    with mysql_client.connect(database) as connection:
        connection.execute(
            "SELECT 1"
        )
        connection.execute("INSERT INTO boss_limit(user_id,integral) VALUES('u', 20)")
        connection.commit()


def test_boss_integral_read_reports_missing_schema_without_creating_it(tmp_path: Path) -> None:
    missing = tmp_path / "missing.sqlite3"
    snapshot = BossIntegralApplication(missing).get_integral("u")
    assert (snapshot.status, snapshot.integral) == ("schema_missing", 0)
    assert not missing.exists()

    database = tmp_path / "empty.sqlite3"
    mysql_client.connect(database).close()
    snapshot = BossIntegralApplication(database).get_integral("u")
    assert (snapshot.status, snapshot.integral) == ("schema_missing", 0)
    with mysql_client.connect(database) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='boss_limit'"
        ).fetchone()[0] == 0


def test_boss_integral_rank_missing_database_or_schema_is_read_only(tmp_path: Path) -> None:
    missing = tmp_path / "missing.sqlite3"
    application = BossIntegralApplication(missing)
    assert application.top_integrals() == []
    assert not missing.exists()

    database = tmp_path / "empty.sqlite3"
    mysql_client.connect(database).close()
    assert BossIntegralApplication(database).top_integrals() == []
    with mysql_client.connect(database) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='boss_limit'"
        ).fetchone()[0] == 0


def test_reward_service_uses_boss_integral_application() -> None:
    source = Path(__file__).parents[1] / (
        "nonebot_plugin_xiuxian_2/features/package_reward/grants.py"
    )
    text = source.read_text(encoding="utf-8")
    assert "BossIntegralApplication" in text
    assert "self.boss_integral_application.grant_integral(" in text
    assert "player_data_manager.update_or_write_data" not in text


def test_boss_integral_rank_handler_uses_feature_read_model() -> None:
    source = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    text = source.read_text(encoding="utf-8")
    start = text.index("@boss_integral_rank.handle")
    end = text.index("BOSSDROPSPATH =", start)
    handler = text[start:end]

    assert "boss_integral_application.top_integrals_snapshot_with_rank(" in handler
    assert "display_snapshot_freshness(snapshot)" in handler
    assert "player_data_manager" not in handler
    assert "get_user_names_by_ids" in handler


def test_boss_integral_read_handlers_use_feature_snapshot() -> None:
    source = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    text = source.read_text(encoding="utf-8")

    # Exchange reads are owned by BossPurchaseCommandApplication; only the
    # remaining direct read-model handlers stay in this legacy facade.
    assert text.count("boss_integral_application.get_integral(user_id)") == 3
    assert "get_user_boss_fight_info" not in text
    assert "save_user_boss_fight_info" not in text
    assert any(
        isinstance(node, ast.ImportFrom) and node.module == "boss_limit"
        and any(alias.name == "DAILY_BATTLE_COUNT" for alias in node.names)
        for node in ast.walk(ast.parse(text))
    )
    assert "player_data_manager" not in text
    assert text.count('if integral_snapshot.status == "schema_missing":') == 1
