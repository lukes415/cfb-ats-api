"""
/v1/teams/next-game picks the season the games belong to, not the calendar year.

A CFB season ends with the bowls and the playoff in January. Before this, the
route asked CFBD for the calendar year's games, so from Jan 1 it looked in the
next season and the bowl and playoff games of the current one dropped out.

CFBD and the model are stubbed out, so this runs with no API key and no network.
"""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

TEXAS_ID = 251
OHIO_STATE_ID = 194
GEORGIA_ID = 61


def _game(game_id, home_id, away_id, start, week, home="Home", away="Away"):
    return {
        "id": game_id, "homeId": home_id, "awayId": away_id,
        "homeTeam": home, "awayTeam": away,
        "startDate": start, "week": week, "venueId": None, "neutralSite": True,
    }


# 2026 season: a December bowl and a January playoff game.
BOWL_2026 = _game(901, TEXAS_ID, OHIO_STATE_ID, "2026-12-31T20:00:00.000Z", 1, "Texas", "Ohio State")
PLAYOFF_2026 = _game(902, GEORGIA_ID, TEXAS_ID, "2027-01-09T00:30:00.000Z", 1, "Georgia", "Texas")
# 2027 season opener, already on CFBD's schedule.
OPENER_2027 = _game(903, TEXAS_ID, GEORGIA_ID, "2027-08-28T23:00:00.000Z", 1, "Texas", "Georgia")

GAMES_BY_SEASON = {2026: [BOWL_2026, PLAYOFF_2026], 2027: [OPENER_2027]}


def _run(monkeypatch, now, team_ids):
    """Call next-game as of `now` with CFBD and the model stubbed.
    Returns (response, games fetch mock, game details mock, featurizer mock)."""
    monkeypatch.chdir(REPO_ROOT)
    import routes.teams as teams
    import services.model_loader as model_loader
    from services.cfbd_service import cfbd_service

    games_mock = AsyncMock(side_effect=lambda year: GAMES_BY_SEASON.get(year, []))
    details_mock = AsyncMock(return_value={"weather": {}, "lines": {"spread": -3.5}})
    feature_mock = AsyncMock(return_value=MagicMock())
    monkeypatch.setattr(cfbd_service, "fetch_games_for_year", games_mock)
    monkeypatch.setattr(cfbd_service, "fetch_game_details", details_mock)
    monkeypatch.setattr(teams, "build_feature_row", feature_mock)
    monkeypatch.setattr(teams, "_now", lambda: now)
    monkeypatch.setattr(model_loader, "predictions_enabled", True)
    monkeypatch.setattr(model_loader, "_feature_columns", [])
    monkeypatch.setattr(model_loader, "predict", lambda df, home, away: (home, 0.6, []))

    resp = asyncio.run(teams.get_next_games(team_ids=team_ids))
    return resp, games_mock, details_mock, feature_mock


def test_december_uses_this_years_season(monkeypatch):
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    resp, games_mock, details_mock, feature_mock = _run(monkeypatch, now, str(TEXAS_ID))

    assert [c.args[0] for c in games_mock.await_args_list] == [2026]
    [game] = resp.games
    assert game.id == "901"  # the bowl
    assert game.season == 2026
    assert details_mock.await_args.args[2] == 2026
    assert feature_mock.await_args.kwargs["season"] == 2026


def test_january_keeps_the_previous_seasons_playoff_game(monkeypatch):
    now = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
    resp, games_mock, details_mock, feature_mock = _run(monkeypatch, now, str(TEXAS_ID))

    assert sorted(c.args[0] for c in games_mock.await_args_list) == [2026, 2027]
    [game] = resp.games
    assert game.id == "902"  # the playoff game, not next August's opener
    assert game.season == 2026
    assert game.prediction is not None
    assert details_mock.await_args.args[2] == 2026
    assert feature_mock.await_args.kwargs["season"] == 2026


def test_after_the_title_game_the_next_seasons_opener_shows(monkeypatch):
    now = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc)
    resp, _, details_mock, feature_mock = _run(monkeypatch, now, str(TEXAS_ID))

    [game] = resp.games
    assert game.id == "903"
    assert game.season == 2027
    assert details_mock.await_args.args[2] == 2027
    assert feature_mock.await_args.kwargs["season"] == 2027


@pytest.mark.parametrize("month, expected", [
    (1, [2026, 2027]), (7, [2026, 2027]), (8, [2027]), (12, [2027]),
])
def test_seasons_to_search(month, expected):
    from routes.teams import seasons_to_search
    assert seasons_to_search(datetime(2027, month, 15, tzinfo=timezone.utc)) == expected
