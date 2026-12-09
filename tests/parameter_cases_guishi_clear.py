"""Privileged bulk clear uses isolated assets and real dispatch/permission checks."""
from tests import mysql_client
from unittest.mock import patch

from tests.parameter_cases_guishi import setup
from tests.parameter_cases_guishi_return import integrity, state
from tests.parameter_cases_market import herb


