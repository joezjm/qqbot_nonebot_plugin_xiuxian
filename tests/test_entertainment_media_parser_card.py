from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2 import paths
from nonebot_plugin_xiuxian_2.features.entertainment.presentation.media_parser import card


class MediaParserCardTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
