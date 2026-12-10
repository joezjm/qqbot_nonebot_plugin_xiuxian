from __future__ import annotations

from tests import mysql_client
import unittest

from tests import test_arena_challenge_purchase_service as legacy_fixtures
from tests import test_arena_challenge_purchase_repository as purchase_fixtures
from tests import test_arena_challenge_ticket_repository as ticket_fixtures
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from tests.test_db_backend import db_backend


class NumericArenaCountsTests(unittest.TestCase):
    @staticmethod
    def snapshot(fixture, receipt):
        result = []
        for path in (fixture.game, fixture.player):
            with mysql_client.connect(path) as conn:
                result.append([line for line in conn.iterdump() if not line.startswith(f'INSERT INTO "{receipt}"')])
        return result


