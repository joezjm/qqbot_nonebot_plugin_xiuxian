import os

import pytest

from nonebot_plugin_xiuxian_2.adapters.web.web_runtime import web_enabled_from_env


def test_web_status_defaults_to_enabled(monkeypatch):
    monkeypatch.delenv("XIUXIAN_WEB_STATUS", raising=False)

    assert web_enabled_from_env() is True
    # The default applies in-process only; nothing is written back to the environment.
    assert "XIUXIAN_WEB_STATUS" not in os.environ


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "on"])
def test_web_status_accepts_enabled_values(monkeypatch, value):
    monkeypatch.setenv("XIUXIAN_WEB_STATUS", value)

    assert web_enabled_from_env() is True


@pytest.mark.parametrize("value", ["0", "false", "FALSE", "no", "off"])
def test_web_status_accepts_disabled_values(monkeypatch, value):
    monkeypatch.setenv("XIUXIAN_WEB_STATUS", value)

    assert web_enabled_from_env() is False


def test_web_status_rejects_invalid_value(monkeypatch):
    monkeypatch.setenv("XIUXIAN_WEB_STATUS", "maybe")

    with pytest.raises(ValueError, match="XIUXIAN_WEB_STATUS"):
        web_enabled_from_env()
