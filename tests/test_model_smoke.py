"""
Smoke test for the real model in ../cfb-ats-data.

It loads the committed model the same way the API does at startup, builds one
game's features with the API's featurizer (CFBD calls stubbed out), and checks
that a prediction comes back. It doesn't measure accuracy. It catches library
upgrades that stop the model from loading or predicting, such as
scikit-learn 1.10 or category-encoders 2.13.

Skips when the cfb-ats-data repo isn't checked out next to this one.
"""
import asyncio
import math
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

ALABAMA_ID = 333  # SEC, from reference_data/all_teams.json
OHIO_STATE_ID = 194  # Big Ten

SAMPLE_GAMES = [
    {"id": "1", "homeId": ALABAMA_ID, "awayId": 1, "startDate": "2025-09-06T19:00:00Z", "covered": 1},
    {"id": "2", "homeId": 2, "awayId": OHIO_STATE_ID, "startDate": "2025-09-06T19:00:00Z", "covered": 0},
]
SAMPLE_ELO = [{"team": "Alabama", "elo": 1720}, {"team": "Ohio State", "elo": 1760}]
SAMPLE_GAME_DETAILS = {"weather": {"temperature": 78, "precipitation": 0}, "lines": {"spread": -3.5}}


def test_real_model_scores_a_sample_game(monkeypatch):
    # The API resolves MODEL_PATH and the reference data from the repo root.
    monkeypatch.chdir(REPO_ROOT)
    from config import MODEL_PATH

    if not MODEL_PATH.exists():
        pytest.skip(f"No model at {MODEL_PATH}; clone cfb-ats-data next to cfb-ats-api")

    import services.model_loader as ml
    from services.cfbd_service import cfbd_service
    from services.featurizer import build_feature_row

    # Put the loader's module state back afterwards so other tests aren't affected.
    for name in ("_model", "_feature_columns", "_top_factors", "predictions_enabled"):
        monkeypatch.setattr(ml, name, getattr(ml, name))

    monkeypatch.setattr(cfbd_service, "fetch_elo_for_week", AsyncMock(return_value=SAMPLE_ELO))
    monkeypatch.setattr(cfbd_service, "fetch_coaches_for_year", AsyncMock(return_value=[]))
    monkeypatch.setattr(cfbd_service, "fetch_games_for_year", AsyncMock(return_value=SAMPLE_GAMES))
    monkeypatch.setattr(cfbd_service, "fetch_game_details", AsyncMock(return_value=SAMPLE_GAME_DETAILS))

    ml.load(str(MODEL_PATH))
    assert ml.predictions_enabled is True

    feature_df = asyncio.run(build_feature_row(
        game_id="smoke-test",
        home_team_id=ALABAMA_ID,
        away_team_id=OHIO_STATE_ID,
        venue_id=0,
        game_date=datetime(2025, 9, 13, 19, 0, tzinfo=timezone.utc),
        week=3,
        season=2025,
        neutral=False,
        feature_columns=ml._feature_columns,
    ))

    pick_id, prob, factors = ml.predict(feature_df, ALABAMA_ID, OHIO_STATE_ID)

    assert pick_id in (ALABAMA_ID, OHIO_STATE_ID)
    assert math.isfinite(prob) and 0.5 <= prob <= 1.0
    assert factors
