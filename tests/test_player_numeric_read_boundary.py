from __future__ import annotations

import threading
import unittest
from unittest.mock import patch

from tests.test_player_field_list_cache import module
from tests import test_partner_cultivation_transaction as partner_tests
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.buff import partner_storage


class PlayerNumericReadBoundaryTests(unittest.TestCase):
    setUp = partner_tests.Tests.setUp
    tearDown = partner_tests.Tests.tearDown
    call = partner_tests.Tests.call

