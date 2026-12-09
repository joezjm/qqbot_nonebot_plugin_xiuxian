"""Recovery ticks must report verified batches, including partial failure."""
from tests import mysql_client
import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from unittest.mock import patch

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from nonebot_plugin_xiuxian_2.features.base.stamina_application import PlayerStaminaApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_scheduled_job_failure_visibility import _execute_job

nonebot.init()
from nonebot_plugin_xiuxian_2.adapters.nonebot import cooldown as lay_out
from nonebot_plugin_xiuxian_2.adapters.nonebot import player_checks as utils


@pytest.fixture
def recovery(tmp_path):
    database = tmp_path / 'recovery.db'
    with DatabaseUnitOfWork(database) as uow:
        uow.execute('DROP TRIGGER refuse_recovery')
        for uid, amount in (('first', 0), ('second', 1), ('third', 2)):
            uow.execute('INSERT INTO user_xiuxian VALUES(?,?)', (uid, amount))
        uow.execute('CREATE TABLE isolated_effect(value TEXT)')
    app = PlayerStaminaApplication(database)
    config = SimpleNamespace(max_stamina=10, stamina_recovery_points=3)
    with patch.object(utils, '_player_stamina_application', app), patch.object(lay_out, 'XiuConfig', return_value=config):
        yield SimpleNamespace(database=database, app=app, config=config)


def snapshot(recovery):
    with DatabaseUnitOfWork(recovery.database, read_only=True) as uow:
        return [uow.query_all('SELECT rowid,user_id,user_stamina FROM user_xiuxian ORDER BY rowid'),
                uow.query_all('SELECT * FROM isolated_effect')]


