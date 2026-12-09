from __future__ import annotations

import asyncio
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

@pytest.fixture(scope="module")
def dongfu_help_probe(tmp_path_factory):
    report = tmp_path_factory.mktemp("xiuxian-dongfu-help") / "parameters.json"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.parameter_probe",
            "--group",
            "dongfu-help",
            "--report",
            str(report),
        ],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        timeout=180,
    )
    payload = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    details = json.dumps(payload.get("results", []), ensure_ascii=False, indent=2)
    assert result.returncode == 0, result.stdout + result.stderr + details
    assert payload.get("summary") == {"pass": 1}, details
    return payload


