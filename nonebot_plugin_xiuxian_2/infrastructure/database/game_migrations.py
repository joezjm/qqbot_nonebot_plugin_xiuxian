from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from nonebot.log import logger
from ...paths import get_paths

from . import backend as db_backend


CORE_DB = get_paths().game_db
MIGRATION_TABLE = "xiuxian_schema_migrations"
Migration = Callable[[Any], None]
_REPORTED_MISSING: set[str] = set()


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _is_mysql() -> bool:
    return db_backend.get_active_database_backend() == "mysql"


def _schema_owned_by_migration_step(exc: Exception) -> bool:
    """Whether a unit of work refused DDL because the object is absent on MySQL.

    On MySQL the schema is created by the migration step only; the statements
    here then act as a check of what that step should have provided.
    """
    return type(exc).__name__ == "DDLNotAllowedError"


def _skip_index_ddl(conn, table_name: str, index_name: str, *, repairable: bool) -> bool:
    """Whether the caller must not issue its ``CREATE INDEX``.

    On MySQL indexes come from the migration step only.  A unit of work refuses
    DDL, and any refused statement poisons the connection for the rest of the
    transaction, so absence is inspected first instead of being caught.
    ``repairable`` indexes are plain ones that ``91-core-runtime.sql`` provides;
    the others are legacy engine expression indexes without a MySQL equivalent.
    """
    if not _is_mysql():
        return False
    if not conn.index_exists(table_name, index_name):
        if index_name in _REPORTED_MISSING:
            return True
        _REPORTED_MISSING.add(index_name)  # once per process, not on every manager
        if repairable:
            logger.warning(
                f"[xiuxian-db] 缺少热点索引 {index_name}（table={table_name}）："
                "MySQL 结构由迁移步骤创建，请执行 bash scripts/install_macos.sh update 补全"
            )
        else:
            # Known and unchangeable on MySQL: these legacy engine expression
            # indexes never exist there, so this is not news on every start.
            # Kept at DEBUG for an operator who wants to see what was skipped.
            logger.debug(
                f"[xiuxian-db] MySQL 不提供表达式索引 {index_name}（table={table_name}），已跳过"
            )
    return True


def _ensure_migration_table(conn):
    try:
        conn.execute(
            f"""
        CREATE TABLE IF NOT EXISTS {db_backend.quote_ident(MIGRATION_TABLE)} (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
        )
    except Exception as exc:
        if not _schema_owned_by_migration_step(exc):
            raise
        raise RuntimeError(
            f"[xiuxian-db] {MIGRATION_TABLE} 表不存在：MySQL 结构由迁移步骤创建，"
            "请执行 bash scripts/install_macos.sh update 补全后再启动"
        ) from exc


def _migration_applied(conn, version: str, applied: set[str] | None = None) -> bool:
    """Whether ``version`` is recorded; ``applied`` is every recorded version, read once."""
    if applied is not None:
        return version in applied
    cur = conn.cursor()
    cur.execute(
        f"SELECT 1 FROM {db_backend.quote_ident(MIGRATION_TABLE)} WHERE version = %s LIMIT 1",
        (version,),
    )
    return cur.fetchone() is not None


def _applied_migrations(conn) -> set[str]:
    cur = conn.cursor()
    cur.execute(f"SELECT version FROM {db_backend.quote_ident(MIGRATION_TABLE)}")
    return {str(row[0]) for row in (cur.fetchall() or [])}


def _mark_migration_applied(conn, version: str):
    conn.execute(
        f"""
        INSERT OR IGNORE INTO {db_backend.quote_ident(MIGRATION_TABLE)} (version, applied_at)
        VALUES (%s, %s)
        """,
        (version, _now_str()),
    )


def _create_index(conn, index_name: str, table_name: str, columns: list[str]):
    if not conn.table_exists(table_name):
        return

    available = {name.lower() for name in conn.column_names(table_name)}
    if not all(column.lower() in available for column in columns):
        return

    column_sql = ", ".join(db_backend.quote_ident(column) for column in columns)
    if _skip_index_ddl(conn, table_name, index_name, repairable=True):
        return
    conn.execute(
        f"""
        CREATE INDEX IF NOT EXISTS {db_backend.quote_ident(index_name)}
        ON {db_backend.quote_ident(table_name)} ({column_sql})
        """
    )


def _create_numeric_rank_index(
    conn,
    index_name: str,
    table_name: str,
    column_name: str,
):
    """Create a numeric ordering index without making startup depend on old data."""
    if not conn.table_exists(table_name):
        return
    if _skip_index_ddl(conn, table_name, index_name, repairable=False):
        return

    available = {name.lower() for name in conn.column_names(table_name)}
    if column_name.lower() not in available:
        return

    expression = (
        f"xiuxian_int_text({db_backend.quote_ident(column_name)}) "
        "COLLATE xiuxian_integer"
    )
    try:
        conn.execute(
            f"""
            CREATE INDEX IF NOT EXISTS {db_backend.quote_ident(index_name)}
            ON {db_backend.quote_ident(table_name)} ({expression})
            """
        )
    except Exception as exc:
        # A legacy value may make a user-defined numeric function reject an
        # index build.  Keep startup usable and retain the exact scope/reason.
        logger.warning(
            f"[xiuxian-db] 跳过数值排行索引 {index_name}："
            f"table={table_name}, column={column_name}, error={exc}"
        )


def _create_numeric_rank_key_index(
    conn,
    index_name: str,
    table_name: str,
    column_name: str,
):
    """Index arbitrary-integer keys for fast range counts in personal ranks."""
    if not conn.table_exists(table_name):
        return
    if _skip_index_ddl(conn, table_name, index_name, repairable=False):
        return

    available = {name.lower() for name in conn.column_names(table_name)}
    if column_name.lower() not in available:
        return

    expression = f"xiuxian_int_sort_key_compact({db_backend.quote_ident(column_name)})"
    try:
        conn.execute(
            f"""
            CREATE INDEX IF NOT EXISTS {db_backend.quote_ident(index_name)}
            ON {db_backend.quote_ident(table_name)} ({expression})
            """
        )
    except Exception as exc:
        logger.warning(
            f"[xiuxian-db] 跳过数值排行键索引 {index_name}："
            f"table={table_name}, column={column_name}, error={exc}"
        )


def realm_level_order_expression() -> str:
    """Keep leaderboard SQL and its composite index on the same realm ordering."""
    from ..config.main import convert_rank

    rank_mapping = {rank: idx for idx, rank in enumerate(convert_rank("江湖好手")[1])}
    branches = []
    for level, value in sorted(rank_mapping.items(), key=lambda item: item[1], reverse=True):
        escaped_level = level.replace("'", "''")
        branches.append(f"WHEN '{escaped_level}' THEN '{value:02}'")
    return "(CASE level " + " ".join(branches) + " ELSE level END)"


def _create_realm_rank_index(conn) -> None:
    if not conn.table_exists("user_xiuxian"):
        return
    if _skip_index_ddl(conn, "user_xiuxian", "idx_user_xiuxian_realm_rank_v1", repairable=False):
        return
    available = {name.lower() for name in conn.column_names("user_xiuxian")}
    if not {"exp", "level", "user_name"}.issubset(available):
        return

    try:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_xiuxian_realm_rank_v1 "
            'ON user_xiuxian (xiuxian_int_sort_key_compact("exp") DESC, '
            f"{realm_level_order_expression()} ASC) WHERE user_name IS NOT NULL"
        )
    except Exception as exc:
        logger.warning(
            "[xiuxian-db] 跳过境界排行索引 idx_user_xiuxian_realm_rank_v1："
            f"table=user_xiuxian, error={exc}"
        )


def _create_root_rank_index(conn) -> None:
    if not conn.table_exists("user_xiuxian"):
        return
    if _skip_index_ddl(conn, "user_xiuxian", "idx_user_xiuxian_root_rank_v1", repairable=False):
        return
    available = {name.lower() for name in conn.column_names("user_xiuxian")}
    if not {"root_level", "user_name"}.issubset(available):
        return

    try:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_xiuxian_root_rank_v1 "
            "ON user_xiuxian (root_level DESC) WHERE user_name IS NOT NULL"
        )
    except Exception as exc:
        logger.warning(
            "[xiuxian-db] 跳过轮回排行索引 idx_user_xiuxian_root_rank_v1："
            f"table=user_xiuxian, error={exc}"
        )


def _create_public_rank_indexes(conn) -> None:
    _create_numeric_rank_key_index(
        conn,
        "idx_user_xiuxian_power_rank_key_v1",
        "user_xiuxian",
        "power",
    )
    _create_root_rank_index(conn)


def _create_sect_owner_numeric_index(conn) -> None:
    if not conn.table_exists("user_xiuxian"):
        return
    available = {name.lower() for name in conn.column_names("user_xiuxian")}
    if "user_id" not in available:
        return

    # Owner IDs have INTEGER affinity; retain the original equality after this seek.
    if _skip_index_ddl(conn, "user_xiuxian", "idx_user_xiuxian_user_id_numeric_v1", repairable=False):
        return
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_xiuxian_user_id_numeric_v1 "
        "ON user_xiuxian(CAST(user_id AS NUMERIC))"
    )


def _create_numeric_rank_generation(conn) -> None:
    """Track score-set changes so cached exact personal ranks stay current."""
    if _is_mysql():
        # The counting triggers are legacy engine-only on MySQL.  Without them the
        # generation never advances, so the row must not exist either: readers
        # then fall back to uncached exact ranks instead of stale ones.
        return
    if not conn.table_exists("user_xiuxian"):
        return
    available = {name.lower() for name in conn.column_names("user_xiuxian")}
    if not {"user_id", "exp", "stone"}.issubset(available):
        return

    conn.execute(
        "CREATE TABLE IF NOT EXISTS xiuxian_numeric_rank_generation ("
        "singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
        "generation INTEGER NOT NULL DEFAULT 0)"
    )
    conn.execute(
        "INSERT OR IGNORE INTO xiuxian_numeric_rank_generation(singleton,generation) "
        "VALUES(1,0)"
    )
    for operation, condition in (
        ("insert", ""),
        ("delete", ""),
        (
            "update",
            " WHEN NEW.user_id IS NOT OLD.user_id "
            "OR NEW.exp IS NOT OLD.exp OR NEW.stone IS NOT OLD.stone",
        ),
    ):
        conn.execute(
            f"CREATE TRIGGER IF NOT EXISTS xiuxian_numeric_rank_generation_{operation} "
            f"AFTER {operation.upper()} ON user_xiuxian{condition} "
            "BEGIN UPDATE xiuxian_numeric_rank_generation "
            "SET generation=generation+1 WHERE singleton=1; END"
        )


def _migration_20261126_0002_independent_numeric_rank_generation(conn) -> None:
    """Retain legacy invalidation while tracking each score column separately."""
    if _is_mysql():
        return  # see _create_numeric_rank_generation: no triggers, no row
    _create_numeric_rank_generation(conn)
    if not conn.table_exists("xiuxian_numeric_rank_generation"):
        return
    available = {name.lower() for name in conn.column_names("user_xiuxian")}
    if not {"user_id", "exp", "stone"}.issubset(available):
        return

    generation_columns = {
        name.lower() for name in conn.column_names("xiuxian_numeric_rank_generation")
    }
    for column in ("exp_generation", "stone_generation"):
        if column not in generation_columns:
            conn.execute(
                f"ALTER TABLE xiuxian_numeric_rank_generation "
                f"ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0"
            )

    for operation in ("insert", "delete", "update"):
        name = f"xiuxian_numeric_rank_generation_{operation}"
        conn.execute(f"DROP TRIGGER IF EXISTS {name}")
        if operation == "update":
            condition = (
                " WHEN NEW.user_id IS NOT OLD.user_id "
                "OR NEW.exp IS NOT OLD.exp OR NEW.stone IS NOT OLD.stone"
            )
            increments = (
                "exp_generation=exp_generation+(NEW.exp IS NOT OLD.exp), "
                "stone_generation=stone_generation+(NEW.stone IS NOT OLD.stone)"
            )
        else:
            condition = ""
            increments = (
                "exp_generation=exp_generation+1, "
                "stone_generation=stone_generation+1"
            )
        conn.execute(
            f"CREATE TRIGGER {name} AFTER {operation.upper()} "
            f"ON user_xiuxian{condition} "
            "BEGIN UPDATE xiuxian_numeric_rank_generation "
            f"SET generation=generation+1, {increments} WHERE singleton=1; END"
        )


def _ensure_core_indexes(conn):
    """热点表索引：幂等执行，不依赖迁移版本。"""
    for index_name, table_name, columns in (
        ("idx_user_xiuxian_user_id", "user_xiuxian", ["user_id"]),
        ("idx_user_xiuxian_user_name", "user_xiuxian", ["user_name"]),
        ("idx_user_xiuxian_sect_id", "user_xiuxian", ["sect_id"]),
        ("idx_user_cd_user_id", "user_cd", ["user_id"]),
        ("idx_user_cd_create_time", "user_cd", ["create_time"]),
        ("idx_back_goods_id", "back", ["goods_id"]),
        ("idx_sects_owner", "sects", ["sect_owner"]),
        ("idx_buffinfo_user_id", "buffinfo", ["user_id"]),
    ):
        _create_index(conn, index_name, table_name, columns)

    _create_sect_owner_numeric_index(conn)
    _create_numeric_rank_index(
        conn,
        "idx_user_xiuxian_exp_numeric_rank",
        "user_xiuxian",
        "exp",
    )
    _create_numeric_rank_index(
        conn,
        "idx_user_xiuxian_stone_numeric_rank",
        "user_xiuxian",
        "stone",
    )
    _create_numeric_rank_key_index(
        conn,
        "idx_user_xiuxian_exp_rank_key_v2",
        "user_xiuxian",
        "exp",
    )
    _create_numeric_rank_key_index(
        conn,
        "idx_user_xiuxian_stone_rank_key_v2",
        "user_xiuxian",
        "stone",
    )
    _create_public_rank_indexes(conn)
    _create_realm_rank_index(conn)


def _ensure_user_xiuxian_unique_index(conn):
    """Install the identity constraint only after the duplicate migration runs."""
    if conn.table_exists("user_xiuxian"):
        if _is_mysql() and not conn.index_exists("user_xiuxian", "idx_user_xiuxian_user_id_unique"):
            raise RuntimeError(
                "[xiuxian-db] 缺少唯一索引 idx_user_xiuxian_user_id_unique："
                "MySQL 结构由迁移步骤创建，请执行 bash scripts/install_macos.sh update 补全"
            )
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_user_xiuxian_user_id_unique
            ON user_xiuxian (user_id)
            """
        )
    # 「刷新状态」「灵石加速」按玩家找未结算的修炼；没有这个索引每次都是全表扫描。
    _create_index(
        conn, "idx_normal_training_user_status", "normal_training_operations", ["user_id", "status"]
    )


def _migration_20260717_0001_dedupe_user_xiuxian(conn):
    """
    拆散 user_xiuxian 中重复的 user_id 行，再依赖唯一索引防复发。

    策略：同一 user_id 保留 id 最小（最早）的一行；
    其余行改写为 `{user_id}__dup{id}`，保留角色数据便于人工合并。
    身外化身本身使用独立 avatar_id，不会产生同 openid 双行；
    重复行通常来自：并发注册、ID 迁移碰撞、或脏写入。
    """
    if not conn.table_exists("user_xiuxian"):
        return

    cur = conn.cursor()
    cur.execute(
        """
        SELECT user_id, COUNT(*) AS c
        FROM user_xiuxian
        GROUP BY user_id
        HAVING COUNT(*) > 1
        """
    )
    dups = cur.fetchall() or []
    for user_id, _count in dups:
        uid = str(user_id)
        cur.execute(
            "SELECT id FROM user_xiuxian WHERE user_id=%s ORDER BY id ASC",
            (uid,),
        )
        ids = [int(row[0]) for row in (cur.fetchall() or [])]
        if len(ids) <= 1:
            continue
        keep_id = ids[0]
        for rid in ids[1:]:
            new_uid = f"{uid}__dup{rid}"
            # 避免二次冲突
            n = 0
            candidate = new_uid
            while True:
                cur.execute(
                    "SELECT 1 FROM user_xiuxian WHERE user_id=%s LIMIT 1",
                    (candidate,),
                )
                if cur.fetchone() is None:
                    break
                n += 1
                candidate = f"{new_uid}_{n}"
            cur.execute(
                "UPDATE user_xiuxian SET user_id=%s WHERE id=%s",
                (candidate, rid),
            )
            logger.warning(
                f"[xiuxian-db] 拆散重复 user_id：保留 id={keep_id} 的 {uid}，"
                f"将 id={rid} 改写为 {candidate}"
            )


def _migration_20261125_0001_compact_numeric_rank_keys(conn):
    """Rebuild rank indexes after switching their arbitrary-integer key encoding."""
    if _is_mysql():
        return  # no legacy key index exists there and DROP INDEX is refused anyway
    if not conn.table_exists("user_xiuxian"):
        return

    for column in ("exp", "stone"):
        old_index = f"idx_user_xiuxian_{column}_rank_key"
        conn.execute(f"DROP INDEX IF EXISTS {db_backend.quote_ident(old_index)}")
        _create_numeric_rank_key_index(
            conn,
            f"idx_user_xiuxian_{column}_rank_key_v2",
            "user_xiuxian",
            column,
        )


def _migration_20260707_0001_runtime_marker(conn):
    """建立迁移基线；实际热点索引由 _ensure_core_indexes 幂等维护。"""
    _ensure_core_indexes(conn)


CORE_MIGRATIONS: list[tuple[str, Migration]] = [
    ("20260707_0001_runtime_marker", _migration_20260707_0001_runtime_marker),
    ("20260717_0001_dedupe_user_xiuxian", _migration_20260717_0001_dedupe_user_xiuxian),
    ("20261125_0001_compact_numeric_rank_keys", _migration_20261125_0001_compact_numeric_rank_keys),
    ("20261125_0002_realm_rank_index", _create_realm_rank_index),
    ("20261125_0003_public_rank_indexes", _create_public_rank_indexes),
    ("20261126_0001_exact_numeric_rank_generation", _create_numeric_rank_generation),
    (
        "20261126_0002_independent_numeric_rank_generation",
        _migration_20261126_0002_independent_numeric_rank_generation,
    ),
]


def run_core_migrations(database: str | Path = CORE_DB) -> list[str]:
    applied: list[str] = []

    with db_backend.transaction(database) as conn:
        _ensure_migration_table(conn)
        # One query for every recorded version: one per version was a round
        # trip to the system tables each, on every start.
        recorded = _applied_migrations(conn)

        for version, migration in CORE_MIGRATIONS:
            if _migration_applied(conn, version, recorded):
                continue
            migration(conn)
            _mark_migration_applied(conn, version)
            recorded.add(version)
            applied.append(version)

        _ensure_core_indexes(conn)
        _ensure_user_xiuxian_unique_index(conn)

    if applied:
        logger.info(f"[xiuxian-db] 已应用数据库迁移：{', '.join(applied)}")
    return applied
