from pathlib import Path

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
