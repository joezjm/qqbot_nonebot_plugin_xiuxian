"""Shared ranking projections preserve legacy identities and bound name IO."""
from pathlib import Path
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.base.first_user_rows import first_user_rows
from nonebot_plugin_xiuxian_2.features.base.ranking_position import PersonalRank
from nonebot_plugin_xiuxian_2.features.boss.integral_repository import BossIntegralSqlRepository
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import TrainingLeaderboardSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def _legacy(uow, table, field, actor):
    deduped = (
        f'SELECT t.user_id,COALESCE(t."{field}",0) AS value FROM {table} t '
        "WHERE t.user_id IS NOT NULL AND TRIM(CAST(t.user_id AS TEXT))<>'' "
        f"AND t.rowid=(SELECT MIN(c.rowid) FROM {table} c WHERE c.user_id=t.user_id)"
    )
    top = uow.query_all(
        f"SELECT t.user_id,COALESCE(t.{field},0) AS value FROM {table} t "
        "WHERE t.user_id IS NOT NULL AND TRIM(CAST(t.user_id AS TEXT))<>'' "
        f"AND t.rowid=(SELECT MIN(c.rowid) FROM {table} c WHERE c.user_id=t.user_id) "
        f"ORDER BY xiuxian_int_text(COALESCE(t.{field},0)) COLLATE xiuxian_integer DESC,t.rowid ASC LIMIT 50"
    )
    rank = uow.query_one(
        f"WITH ranked AS MATERIALIZED ({deduped}),target AS ("
        "SELECT COALESCE((SELECT value FROM ranked WHERE user_id=?),0) AS value) "
        "SELECT target.value AS value,"
        "COALESCE(SUM(CASE WHEN xiuxian_int_cmp(ranked.value,0)>0 THEN 1 ELSE 0 END),0) AS total,"
        "COALESCE(SUM(CASE WHEN target.value>0 AND xiuxian_int_cmp(ranked.value,target.value)>0 "
        "THEN 1 ELSE 0 END),0) AS better FROM ranked CROSS JOIN target", (actor,),
    ) or {}
    value = max(0, as_int_like(rank.get("value")))
    return top, PersonalRank(int(rank.get("better") or 0) + 1 if value else 0,
                             int(rank.get("total") or 0), value)


class GroupedRankingReadStageTests(unittest.TestCase):


    def test_first_user_projection_accepts_only_controlled_tables_and_schemas(self):
        for table, schema in (("users", "main"), ("training; DROP TABLE training", "main"),
                              ("training", "temp")):
            with self.subTest(table=table, schema=schema), self.assertRaises(ValueError):
                first_user_rows(table, schema=schema)


if __name__ == "__main__":
    unittest.main()
