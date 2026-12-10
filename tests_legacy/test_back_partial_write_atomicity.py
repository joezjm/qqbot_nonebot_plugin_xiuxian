"""Real UOW regression for normal-return rejections after earlier writes."""
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.back import migrations
from nonebot_plugin_xiuxian_2.features.back.alchemy_repository import AlchemySqlRepository
from nonebot_plugin_xiuxian_2.features.back.recovery_item_repository import RecoveryItemSqlRepository
from nonebot_plugin_xiuxian_2.features.back.stone_reward_repository import StoneRewardSqlRepository
from nonebot_plugin_xiuxian_2.features.back.cultivation_item_repository import CultivationItemSqlRepository
from nonebot_plugin_xiuxian_2.features.back.three_cultivation_pill_repository import ThreeCultivationPillSqlRepository
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
def seed(database):
    with DatabaseUnitOfWork(database) as uow:
        pass
        uow.execute("INSERT INTO user_xiuxian VALUES('u','actor',100,1000,100,200,80,1000,120)")
        pass
        uow.executemany("INSERT INTO back VALUES('u',?,5,0,3,2,4,'old','old')", [(1,), (2,)])
        for name in ("alchemy", "recovery_item", "stone_reward", "cultivation_item", "three_cultivation_pill", "item_use"):
            getattr(migrations, "apply_" + name)(uow)
def snapshot(database):
    with DatabaseUnitOfWork(database, read_only=True) as uow:
        tables = [row["name"] for row in uow.query_all(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return {name: uow.query_all(f'SELECT * FROM "{name}" ORDER BY rowid') for name in tables}
def apply(database, kind, operation="same"):
    if kind == "cultivation":
        return CultivationItemSqlRepository(database).apply(
            operation, "u", 1, 2, 50, hp_gain=5, mp_gain=3, atk_gain=1,
            power_multiplier=1.5, track_usage=True)
    if kind == "three":
        return ThreeCultivationPillSqlRepository(database).apply(
            operation, "u", 1, 2, 50, max_exp=5000, power_multiplier=1.5)
    if kind == "recovery":
        return RecoveryItemSqlRepository(database).apply(
            operation, "u", 1, 2, mode="hp_mp", hp_gain=200, mp_gain=300)
    if kind == "stone":
        return StoneRewardSqlRepository(database).apply(
            operation, "u", reward_type="bag", item_id=1, rewards=(10, 20))
    return AlchemySqlRepository(database).apply(operation, "u", 30, [(1, 2), (2, 1)])
class BackPartialWriteAtomicityTests(unittest.TestCase):
    maxDiff = None
    def test_consumption_options_preserve_binding_counters_and_timestamps(self):
        optional = {"bind_num", "day_num", "all_num", "update_time", "action_time"}
        schemas = [optional, set()] + [optional - {column} for column in sorted(optional)]
        for kind in ("cultivation", "three", "recovery", "stone"):
            for columns in schemas:
                for binding in (None, 0, 1, 3, 5):
                    with self.subTest(kind=kind, columns=columns, binding=binding), tempfile.TemporaryDirectory() as directory:
                        database = Path(directory) / "isolated.db"
                        seed(database)
                        with DatabaseUnitOfWork(database) as uow:
                            uow.execute("UPDATE back SET bind_num=? WHERE goods_id=1", (binding,))
                            for column in sorted(optional - columns):
                                uow.execute(f'ALTER TABLE back DROP COLUMN "{column}"')
                        self.assertEqual(apply(database, kind).status, "applied")
                        with DatabaseUnitOfWork(database, read_only=True) as uow:
                            item = uow.query_one("SELECT * FROM back WHERE goods_id=1")
                        self.assertEqual(item["goods_num"], 3)
                        if "bind_num" in columns:
                            bound = binding or 0
                            expected = min(bound, 3) if kind == "stone" or bound < 2 else bound - 2
                            self.assertEqual(item["bind_num"], expected)
                        for column, initial in (("day_num", 2), ("all_num", 4)):
                            if column in columns:
                                self.assertEqual(item[column], initial + (2 if kind in {"cultivation", "recovery"} else 0))
                        for column in ("update_time", "action_time"):
                            if column in columns:
                                self.assertEqual(item[column] == "old", kind == "recovery")
if __name__ == "__main__":
    unittest.main()