from __future__ import annotations

import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from tests import test_repositories as fixture


class CommonCurrencyPrecisionTests(unittest.TestCase):
    setUp = fixture.RepositoryTests.setUp
    tearDown = fixture.RepositoryTests.tearDown
    connection = fixture.RepositoryTests.connection
    read_query = fixture.RepositoryTests.read_query
    log_change = fixture.RepositoryTests.log_change

    def repo(self):
        return fixture.repositories.EconomyRepository(self.connection, int, self.log_change)

    def balances(self):
        return tuple(as_int_like(row[0]) for row in self.read_query(
            "SELECT stone FROM user_xiuxian ORDER BY user_id"))

    def set_balance(self, value):
        with self.connection() as conn:
            conn.execute("UPDATE user_xiuxian SET stone=%s", (bind_sqlite_param(value, exact=True),))
            conn.commit()


if __name__ == "__main__":
    unittest.main()
