from pathlib import Path

import pytest
from pydantic import ValidationError

import config


def test_model_path_defaults_to_sibling_repo(monkeypatch):
    monkeypatch.delenv("MODEL_PATH", raising=False)
    settings = config.Settings(_env_file=None)
    assert settings.model_path == config.DEFAULT_MODEL_PATH


def test_model_path_can_be_overridden_by_env(monkeypatch, tmp_path):
    custom = tmp_path / "elsewhere" / "cfb_ats_model.joblib"
    monkeypatch.setenv("MODEL_PATH", str(custom))
    settings = config.Settings(_env_file=None)
    assert settings.model_path == custom


def test_settings_still_require_both_api_keys(monkeypatch):
    # Production should fail at startup, not on the first request, when a
    # key is missing. conftest.py sets placeholders for tests only.
    monkeypatch.delenv("CFBD_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValidationError) as excinfo:
        config.Settings(_env_file=None)
    missing = {err["loc"][0] for err in excinfo.value.errors()}
    assert missing == {"cfbd_api_key", "openai_api_key"}


def test_settings_have_no_frozen_now_field():
    # Settings.now held datetime.now() from import time and nothing read it.
    assert "now" not in config.Settings.__fields__
