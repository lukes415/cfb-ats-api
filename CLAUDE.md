# cfb-ats-api

FastAPI backend serving college football ATS (against the spread) data and predictions. Sits between the CFBD (College Football Data) API and the `hate-watch-ios` mobile client.

## Running

```bash
uvicorn main:app --reload
```

Requires a `.env` file (copy `.env.example`) with:
```
CFBD_API_KEY=...
OPENAI_API_KEY=...
```
Optional: `MODEL_PATH` (see below) and `PREDICTIONS_ENABLED=false`.

## Tests

```bash
python -m pytest
```

No API keys needed: `tests/conftest.py` sets placeholder keys and no test calls CFBD or OpenAI (they're mocked). The model smoke and featurizer contract tests load `../cfb-ats-data/models/`. CI (`.github/workflows/tests.yml`) runs pytest on Python 3.13 on push to `main` and on PRs, with `cfb-ats-data` checked out alongside.

## Architecture

- `routes/` — one file per resource (games, teams, lines, coaches, venues, weather, chat)
- `services/cfbd_service.py` — all CFBD API calls (30-second timeouts); file-backed JSON cache at `cache.json` to avoid redundant API hits during dev
- `services/chat_service.py` — OpenAI function-calling endpoint for natural language CFB queries
- `services/model_loader.py` — loads the trained sklearn Pipeline (joblib) once at startup via FastAPI's lifespan event; `services/featurizer.py` builds the per-request feature row from cached CFBD data
- `schemas.py` — Pydantic models for all response types
- `reference_data/` — static JSON files for teams and venues (loaded at startup)

## What's mocked vs real

- `/health`, `/live` — real
- `/v1/games`, `/v1/lines`, `/v1/teams`, `/v1/coaches`, `/v1/venues`, `/v1/weather` — real (live CFBD data with caching)
- `/v1/teams/next-game` — real; enriched with venue, weather, spread, and ML prediction; used by `hate-watch-ios`
- `/v1/chat` — real (OpenAI function calling)

## Key notes

- `cfbd_service.py` mixes sync (`requests`) and async (`httpx`) — the sync methods (`fetch_venues`, `fetch_teams`) fetch from CFBD and overwrite `reference_data/all_venues.json` / `all_teams.json`; `/v1/venues` and `/v1/teams` call them only when that file is missing
- Cache is keyed by resource + year (e.g. `games_2024`). Season-wide entries (games, lines, weather, teams, coaches) never expire — clear `cache.json` manually to force a refresh. Two kinds do refresh: ELO is keyed by the current Monday (`elo_{year}_{monday}`), and per-game details (`game_{id}`: venue, weather, spread) are refetched when 3+ days old or the game is within 2 days
- Seasons: a CFB season runs into January, so `/v1/teams/next-game` searches the previous and current season from January through July and uses each game's own season for details, features and the response
- `featurizer.py` takes conferences as of the game's season (the CFBD game record first, then `fetch_teams_for_year(season)`, then static `all_teams.json`), so realigned teams get the right conference
- The `Game` schema in `schemas.py` has many optional fields intended for ML feature engineering, not direct API passthrough
- Model path defaults to `../cfb-ats-data/models/cfb_ats_model.joblib` (override via `MODEL_PATH` env var); if the file is missing or `settings.predictions_enabled` is `False`, the API still boots and `/v1/teams/next-game` just omits the `prediction` field

## Related projects

- `../cfb-ats-data` — produces the trained model + `feature_columns.json` consumed by `model_loader.py`
- `../hate-watch-ios` — iOS client; calls `/v1/teams/next-game` to display upcoming games with predictions for tracked teams
