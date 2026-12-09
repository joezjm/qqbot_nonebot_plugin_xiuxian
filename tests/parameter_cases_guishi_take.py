"""Stored-item commands exercise real time policy, assets, receipts and recovery."""
import asyncio
from datetime import datetime, timezone
import json
from tests import mysql_client
from unittest.mock import patch

from tests.parameter_cases_guishi import setup, statistics
from tests.parameter_cases_guishi_boundaries import transfer_state
from tests.parameter_cases_market import herb


def state(probe):
    return transfer_state(probe) + (probe.rows(probe.context.paths.game_db,
        'SELECT * FROM guishi_take_item_operations ORDER BY operation_id'),)


def seed_storage(probe, item_id, quantity=3):
    probe.seed(probe.context.paths.trade_db, "INSERT INTO guishi_info(user_id,stored_stone,items) VALUES('900001',15,?) "
               "ON CONFLICT(user_id) DO UPDATE SET items=excluded.items", (json.dumps({str(item_id): quantity}),))


def inventory(probe, item_id):
    return probe.rows(probe.context.paths.game_db,
                      "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=?", (item_id,))[0]

