"""Request-local reuse retains independent legacy engine transaction boundaries."""
from __future__ import annotations

from contextvars import copy_context
from pathlib import Path
from tests import mysql_client
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import bind_int_param, exact_crystal_integer
from nonebot_plugin_xiuxian_2.infrastructure.database import uow as uow_module


DatabaseUnitOfWork = uow_module.DatabaseUnitOfWork
REAL_CONNECT = mysql_client.connect


class ObservedConnection(mysql_client.Connection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.statements = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.fail = None

    def execute(self, sql, *args, **kwargs):
        self.statements.append(sql)
        if self.fail == "begin" and sql.startswith("BEGIN"):
            self.fail = None
            raise mysql_client.OperationalError("injected begin failure")
        if self.fail == "detach" and sql.startswith("DETACH"):
            self.fail = None
            raise mysql_client.OperationalError("injected detach failure")
        return super().execute(sql, *args, **kwargs)

    def commit(self):
        self.commits += 1
        if self.fail == "commit":
            self.fail = None
            raise mysql_client.OperationalError("injected commit failure")
        return super().commit()

    def rollback(self):
        self.rollbacks += 1
        if self.fail == "rollback":
            self.fail = None
            raise mysql_client.OperationalError("injected rollback failure")
        return super().rollback()

    def close(self):
        try:
            return super().close()
        finally:
            self.closed = True


if __name__ == "__main__":
    unittest.main()
