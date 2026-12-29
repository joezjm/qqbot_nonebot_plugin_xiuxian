from pathlib import Path
import os

from ....paths import get_paths
from ....infrastructure.database import backend as db_backend
from ....infrastructure.filesystem.json_store import load_json_file, save_json_file


class TWO_EXP_CD:
    def __init__(self):
        self.dir_path = Path(__file__).parent
        self.data_path = os.path.join(self.dir_path, "two_exp_cd.json")
        self.data = load_json_file(self.data_path, {"two_exp_cd": {}})

    def __save(self):
        save_json_file(self.data_path, self.data)

    def find_user(self, user_id):
        user_id = str(user_id)
        with db_backend.transaction(get_paths().player_db) as conn:
            table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='partner_two_exp_usage'"
            ).fetchone()
            if table is None:
                # The buff.003 migration may be recorded as applied while the
                # table was dropped by `re_data` (the `two_exp_cd_up` reset
                # command), so the migration runner never recreates it and
                # every read used to raise.  Self-heal instead: recreate the
                # exact schema the migration owns and fall back to the legacy
                # JSON ledger, so the feature keeps working without touching
                # schema_migrations.
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS partner_two_exp_usage("
                    "user_id TEXT PRIMARY KEY,used_count INTEGER NOT NULL DEFAULT 0,"
                    "updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
                )
                legacy_count = int(self.data["two_exp_cd"].get(user_id, 0) or 0)
                conn.execute(
                    "INSERT INTO partner_two_exp_usage(user_id,used_count) VALUES(%s,%s)",
                    (user_id, legacy_count),
                )
                return legacy_count
            row = conn.execute(
                "SELECT used_count FROM partner_two_exp_usage WHERE user_id=%s", (user_id,)
            ).fetchone()
            if row is None:
                legacy_count = int(self.data["two_exp_cd"].get(user_id, 0) or 0)
                conn.execute(
                    "INSERT INTO partner_two_exp_usage(user_id,used_count) VALUES(%s,%s)",
                    (user_id, legacy_count),
                )
                return legacy_count
            return int(row[0])

    def peek_user(self, user_id):
        """只读版 ``find_user``：缺表 / 缺行时同样回落旧 JSON 计数，但不建表、不插行（玩家网页端用）。"""
        from ....infrastructure.database import DatabaseUnitOfWork

        user_id = str(user_id)
        legacy_count = int(self.data["two_exp_cd"].get(user_id, 0) or 0)
        database = get_paths().player_db
        if not db_backend.table_exists(database, "partner_two_exp_usage"):
            return legacy_count
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            row = uow.query_one(
                "SELECT used_count FROM partner_two_exp_usage WHERE user_id=?", (user_id,)
            )
        if row is None:
            return legacy_count
        return int(row["used_count"])

    def add_user(self, user_id) -> bool:
        user_id = str(user_id)
        current = self.find_user(user_id)
        with db_backend.transaction(get_paths().player_db) as conn:
            conn.execute(
                "UPDATE partner_two_exp_usage SET used_count=%s,updated_at=CURRENT_TIMESTAMP WHERE user_id=%s",
                (current + 1, user_id),
            )
        return True

    def re_data(self):
        self.data = {"two_exp_cd": {}}
        self.__save()
        # 每日重置只清空次数：表归 buff.003 迁移所有，MySQL 工作单元禁止 DROP，
        # 其他双修路径（partner_token_repository 等）也要求该表存在。
        with db_backend.transaction(get_paths().player_db) as conn:
            conn.execute("DELETE FROM partner_two_exp_usage")

    def remove_user(self, user_id, count=1):
        user_id = str(user_id)
        current_count = self.find_user(user_id)
        new_count = max(0, current_count - count)
        with db_backend.transaction(get_paths().player_db) as conn:
            conn.execute(
                "UPDATE partner_two_exp_usage SET used_count=%s,updated_at=CURRENT_TIMESTAMP WHERE user_id=%s",
                (new_count, user_id),
            )
        return True


two_exp_cd = TWO_EXP_CD()
