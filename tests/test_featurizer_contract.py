"""
Contract test between the featurizer and the model's feature list.

The model in ../cfb-ats-data was trained on the columns listed in
models/feature_columns.json, in that order. build_feature_row() has to produce
exactly those columns, or the API either crashes on a missing column or
quietly scores games with the wrong inputs.

CFBD is stubbed out, so this runs with no API key and no network. It doesn't
load the model and doesn't check feature values, only names, order and that
every value is a usable number. Skips when cfb-ats-data isn't checked out next
to this repo.
"""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_FEATURE_COUNT = 46

# Columns the featurizer computes that the current model doesn't use.
# build_feature_row() drops them. If this test fails because a new name shows
# up here, the featurizer gained a feature the model was never trained on:
# retrain and update feature_columns.json, or add it to this set on purpose.
COMPUTED_BUT_UNUSED = {"home_fcs", "dew_point", "humidity", "wind_dir", "atm_pressure"}

ALABAMA_ID = 333  # SEC
OHIO_STATE_ID = 194  # Big Ten
BRYANT_DENNY_VENUE_ID = 3657  # America/Chicago, from reference_data/all_venues.json

# Every input filled in, so a missing value in the output means a featurizer bug.
SAMPLE_GAMES = [
    {"id": "1", "homeId": ALABAMA_ID, "awayId": 1, "startDate": "2025-09-06T19:00:00Z", "covered": 1},
    {"id": "2", "homeId": 2, "awayId": OHIO_STATE_ID, "startDate": "2025-09-06T23:00:00Z", "covered": 0},
]
SAMPLE_ELO = [{"team": "Alabama", "elo": 1720}, {"team": "Ohio State", "elo": 1760}]
SAMPLE_COACHES = [
    {"firstName": "Kalen", "lastName": "DeBoer", "seasons": [{"school": "Alabama", "year": 2024}, {"school": "Alabama", "year": 2025}]},
    {"firstName": "Ryan", "lastName": "Day", "seasons": [{"school": "Ohio State", "year": y} for y in range(2019, 2026)]},
]
SAMPLE_GAME_DETAILS = {
    "weather": {
        "temperature": 78, "dew_point": 64, "humidity": 62, "precipitation": 0,
        "weather_condition": 800, "wind_dir": 180, "atm_pressure": 1015,
    },
    "lines": {"spread": -3.5},
}


@pytest.fixture
def model_columns(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)
    from config import MODEL_PATH

    columns_path = MODEL_PATH.parent / "feature_columns.json"
    if not columns_path.exists():
        pytest.skip(f"No {columns_path}; clone cfb-ats-data next to cfb-ats-api")
    with open(columns_path) as f:
        return json.load(f)["columns"]


@pytest.fixture
def featurizer_run(monkeypatch, model_columns):
    """Run build_feature_row once with CFBD stubbed. Returns (output_df, every_column_computed)."""
    import services.featurizer as featurizer
    from services.cfbd_service import cfbd_service

    monkeypatch.setattr(cfbd_service, "fetch_elo_for_week", AsyncMock(return_value=SAMPLE_ELO))
    monkeypatch.setattr(cfbd_service, "fetch_coaches_for_year", AsyncMock(return_value=SAMPLE_COACHES))
    monkeypatch.setattr(cfbd_service, "fetch_games_for_year", AsyncMock(return_value=SAMPLE_GAMES))
    monkeypatch.setattr(cfbd_service, "fetch_game_details", AsyncMock(return_value=SAMPLE_GAME_DETAILS))
    # The sample games have no record for this game, so the featurizer falls back
    # to the season's team list for conferences; keep that off the network too.
    monkeypatch.setattr(cfbd_service, "fetch_teams_for_year", AsyncMock(return_value=[]))

    # Record the full row before build_feature_row() trims it to the model's columns.
    computed = []

    def recording_dataframe(*args, **kwargs):
        df = pd.DataFrame(*args, **kwargs)
        computed.extend(df.columns)
        return df

    monkeypatch.setattr(featurizer, "pd", SimpleNamespace(DataFrame=recording_dataframe))

    try:
        output = asyncio.run(featurizer.build_feature_row(
            game_id="contract-test",
            home_team_id=ALABAMA_ID,
            away_team_id=OHIO_STATE_ID,
            venue_id=BRYANT_DENNY_VENUE_ID,
            game_date=datetime(2025, 9, 13, 19, 0, tzinfo=timezone.utc),
            week=3,
            season=2025,
            neutral=False,
            feature_columns=model_columns,
        ))
    except KeyError:
        missing = sorted(set(model_columns) - set(computed))
        pytest.fail(f"featurizer doesn't build these model columns: {missing}")
    return output, computed


def test_feature_columns_file_lists_46_unique_features(model_columns):
    assert len(model_columns) == EXPECTED_FEATURE_COUNT
    assert len(set(model_columns)) == len(model_columns), "duplicate names in feature_columns.json"


def test_featurizer_output_matches_model_columns_in_order(featurizer_run, model_columns):
    output, _ = featurizer_run
    assert list(output.columns) == model_columns
    assert len(output) == 1


def test_featurizer_output_is_all_numbers_with_no_gaps(featurizer_run):
    output, _ = featurizer_run
    not_numeric = [c for c in output.columns if not pd.api.types.is_numeric_dtype(output[c])]
    assert not not_numeric, f"non-numeric feature columns: {not_numeric}"
    missing = output.columns[output.isna().any()].tolist()
    assert not missing, f"feature columns with no value: {missing}"


def test_featurizer_computes_only_known_extra_columns(featurizer_run, model_columns):
    _, computed = featurizer_run
    assert len(computed) == len(set(computed))
    assert set(computed) - set(model_columns) == COMPUTED_BUT_UNUSED
