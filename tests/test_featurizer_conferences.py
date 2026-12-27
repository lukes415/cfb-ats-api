"""
Season-correct conferences in the featurizer.

A team's conference flags and conference_game have to match the season the
game is in, the way training builds them from each game's own CFBD fields.
Texas State is the example: Sun Belt in 2025, Pac-12 in 2026. Before this,
the featurizer read the static all_teams.json snapshot, so every season got
whatever conference that file happened to hold.

CFBD is stubbed out, so this runs with no API key and no network.
"""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock

REPO_ROOT = Path(__file__).resolve().parents[1]

TEXAS_STATE_ID = 326
TROY_ID = 2653  # Sun Belt in both seasons
BOISE_STATE_ID = 68  # Mountain West in 2025, Pac-12 in 2026
NOTRE_DAME_ID = 87  # FBS Independents
UCONN_ID = 41  # FBS Independents

CONF_COLUMNS = [
    "conference_game",
    "home_in_sunbelt", "home_in_pac12", "home_in_mwc", "home_fcs",
    "away_in_sunbelt", "away_in_pac12", "away_in_mwc", "away_fcs",
]


def _run(monkeypatch, *, game, season, home_id, away_id, season_teams=None, teams_error=None):
    """Build a feature row for `game` with CFBD stubbed. Returns (row dict, teams mock)."""
    monkeypatch.chdir(REPO_ROOT)
    import services.featurizer as featurizer
    from services.cfbd_service import cfbd_service

    teams_mock = AsyncMock(return_value=season_teams or [], side_effect=teams_error)
    monkeypatch.setattr(cfbd_service, "fetch_teams_for_year", teams_mock)
    monkeypatch.setattr(cfbd_service, "fetch_elo_for_week", AsyncMock(return_value=[]))
    monkeypatch.setattr(cfbd_service, "fetch_coaches_for_year", AsyncMock(return_value=[]))
    monkeypatch.setattr(cfbd_service, "fetch_games_for_year", AsyncMock(return_value=[game]))
    monkeypatch.setattr(
        cfbd_service, "fetch_game_details",
        AsyncMock(return_value={"weather": {}, "lines": {"spread": -3.5}}),
    )

    df = asyncio.run(featurizer.build_feature_row(
        game_id=str(game["id"]),
        home_team_id=home_id,
        away_team_id=away_id,
        venue_id=None,
        game_date=datetime(season, 10, 10, 19, 0, tzinfo=timezone.utc),
        week=7,
        season=season,
        neutral=False,
        feature_columns=CONF_COLUMNS,
    ))
    return df.iloc[0].to_dict(), teams_mock


def _game(game_id, home_id, away_id, home_conf, away_conf, conference_game):
    return {
        "id": game_id, "homeId": home_id, "awayId": away_id,
        "startDate": "2099-01-01T00:00:00Z",  # after game_date, so no rest/ATS effects
        "homeConference": home_conf, "awayConference": away_conf,
        "conferenceGame": conference_game,
    }


def test_texas_state_is_sun_belt_in_a_2025_game(monkeypatch):
    game = _game(401, TEXAS_STATE_ID, TROY_ID, "Sun Belt", "Sun Belt", True)
    row, teams_mock = _run(monkeypatch, game=game, season=2025, home_id=TEXAS_STATE_ID, away_id=TROY_ID)

    assert row["home_in_sunbelt"] == 1
    assert row["home_in_pac12"] == 0
    assert row["away_in_sunbelt"] == 1
    assert row["conference_game"] == 1
    teams_mock.assert_not_awaited()  # the game record was enough


def test_texas_state_is_pac12_in_a_2026_game(monkeypatch):
    game = _game(402, TEXAS_STATE_ID, BOISE_STATE_ID, "Pac-12", "Pac-12", True)
    row, _ = _run(monkeypatch, game=game, season=2026, home_id=TEXAS_STATE_ID, away_id=BOISE_STATE_ID)

    assert row["home_in_pac12"] == 1
    assert row["home_in_sunbelt"] == 0
    assert row["away_in_pac12"] == 1
    assert row["away_in_mwc"] == 0
    assert row["conference_game"] == 1


def test_texas_state_vs_troy_is_not_a_conference_game_in_2026(monkeypatch):
    # Old Sun Belt rivals: same conference in 2025, different ones in 2026.
    game = _game(403, TROY_ID, TEXAS_STATE_ID, "Sun Belt", "Pac-12", False)
    row, _ = _run(monkeypatch, game=game, season=2026, home_id=TROY_ID, away_id=TEXAS_STATE_ID)

    assert row["home_in_sunbelt"] == 1
    assert row["away_in_pac12"] == 1
    assert row["away_in_sunbelt"] == 0
    assert row["conference_game"] == 0


def test_null_conference_on_the_game_counts_as_fcs_like_training(monkeypatch):
    game = _game(404, TEXAS_STATE_ID, 999999, "Pac-12", None, False)
    row, teams_mock = _run(monkeypatch, game=game, season=2026, home_id=TEXAS_STATE_ID, away_id=999999)

    assert row["away_fcs"] == 1
    assert row["home_fcs"] == 0
    teams_mock.assert_not_awaited()


def test_falls_back_to_that_seasons_team_list_when_the_game_has_no_conferences(monkeypatch):
    game = {"id": 405, "homeId": TEXAS_STATE_ID, "awayId": BOISE_STATE_ID, "startDate": "2099-01-01T00:00:00Z"}
    season_teams = [
        {"id": TEXAS_STATE_ID, "conference": "Pac-12"},
        {"id": BOISE_STATE_ID, "conference": "Pac-12"},
    ]
    row, teams_mock = _run(
        monkeypatch, game=game, season=2026, home_id=TEXAS_STATE_ID, away_id=BOISE_STATE_ID,
        season_teams=season_teams,
    )

    teams_mock.assert_awaited_once_with(2026)
    assert row["home_in_pac12"] == 1
    assert row["away_in_pac12"] == 1
    assert row["conference_game"] == 1


def test_falls_back_to_the_static_team_file_when_cfbd_fails(monkeypatch):
    game = {"id": 406, "homeId": TEXAS_STATE_ID, "awayId": TROY_ID, "startDate": "2099-01-01T00:00:00Z"}
    row, _ = _run(
        monkeypatch, game=game, season=2025, home_id=TEXAS_STATE_ID, away_id=TROY_ID,
        teams_error=RuntimeError("CFBD unreachable"),
    )

    # all_teams.json is an Oct 2025 snapshot: both Sun Belt.
    assert row["home_in_sunbelt"] == 1
    assert row["away_in_sunbelt"] == 1
    assert row["conference_game"] == 1


def test_two_independents_are_not_a_conference_game_in_the_fallback(monkeypatch):
    game = {"id": 407, "homeId": NOTRE_DAME_ID, "awayId": UCONN_ID, "startDate": "2099-01-01T00:00:00Z"}
    season_teams = [
        {"id": NOTRE_DAME_ID, "conference": "FBS Independents"},
        {"id": UCONN_ID, "conference": "FBS Independents"},
    ]
    row, _ = _run(
        monkeypatch, game=game, season=2025, home_id=NOTRE_DAME_ID, away_id=UCONN_ID,
        season_teams=season_teams,
    )
    assert row["conference_game"] == 0
