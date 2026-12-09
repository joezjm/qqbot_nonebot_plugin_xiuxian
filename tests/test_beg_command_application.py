from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.beg.command_application import BegCommandApplication
from tests import test_beg_application as _beg_base
@pytest.fixture
def command(tmp_path):
    database = _beg_base.BegApplicationTest._database(str(tmp_path))
    with DatabaseUnitOfWork(database) as uow:
        uow.execute("INSERT INTO user_cd VALUES('u','old')")
    config = SimpleNamespace(beg_max_days=7, beg_max_level="limit", beg_lingshi_lower_limit=10,
                             beg_lingshi_upper_limit=30, max_goods_num=10)
    return BegCommandApplication(
        database, Mock(return_value=config), Mock(return_value={"练气境初期": {}, "limit": {}}),
        Mock(return_value={"name_1": "灵石", "amount_1": 500}),
        clock=SimpleNamespace(now=lambda: datetime(2026, 9, 13, 8, 30)),
        rng=SimpleNamespace(randint=lambda lower, upper: 25),
    )
def query(command, sql):
    with DatabaseUnitOfWork(command.repository.database, read_only=True) as uow:
        return uow.query_all(sql)