"""Internal writer scopes preserve live readers without changing caller scopes."""
from contextlib import ExitStack
from contextvars import copy_context
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database.uow import (
    DatabaseUnitOfWork, ReadOnlyConnectionOwner, WriteConnectionOwner,
)
from tests.test_uow_connection_scope import ObservedConnection, REAL_CONNECT


if __name__ == "__main__":
    unittest.main()
