# CFB ATS API
Service to expose ATS model predictions for college football games

## Setup
Needs Python 3.12 or newer (CI runs 3.13).

```bash
pip install -r requirements.txt
cp .env.example .env   # then fill in your keys
uvicorn main:app --reload
```

`.env` settings:
- `cfbd_api_key`, `openai_api_key`: required; the app won't start without both.
- `model_path`: optional. Defaults to `../cfb-ats-data/models/cfb_ats_model.joblib`, so clone `cfb-ats-data` next to this repo or point this at the model file. Also read from a `MODEL_PATH` environment variable.
- `predictions_enabled`: optional, defaults to `true`. Set to `false` to skip loading the model.

The library versions in `requirements.txt` are pinned to the ones the model was saved with; change them only together with a retrained model.

## Tests
```bash
python -m pytest
```
The tests need no API keys and never call CFBD or OpenAI (`tests/conftest.py` sets placeholder keys). The model smoke and contract tests load the model from `../cfb-ats-data`. GitHub Actions runs the suite on every push to `main` and on pull requests, with both repos checked out side by side.

 ## Chatbot Progress
 I updated the chatbot to use function calling to support additional types of queries in the future. I also updated the team matching logic to properly identify "Florida State" instead of "Florida"

 **Example**
 ```bash
 POST /v1/chat
 {
    "question": "How many games did the Florida State play in 2024?"
    "year": 2024
 }
```

**Response**
```json
{
    "answer": "Florida State played 12 games in the 2024 season.",
    "tokens_used": 3984,
    "function_called": "get_team_games",
    "function_args": {
        "team_name": "Florida State"
    },
    "matched_team_from_dataset": "Florida State"
}
```
![Chat API Example](screenshots/games_function_call.png)

## Completed 
 - [x] Add live connectivity to games, coaches, lines, teams, venues, and weather endpoints
 - [x] Build a local caching mechanism to reduce calls to CFBD
- [x] Introduce a natural language endpoint powered by OpenAI to answer questions about the dataset
- [x] Use Pydantic for configuration management and data validations
- [x] Updated the natural language endpoint to use function calling
- [x] Integrate the ATS picks ML model (`cfb-ats-data` Pipeline loaded via `model_loader.py`, features assembled by `featurizer.py`)
- [x] Allow a user to retrieve picks for specific teams of interest
- [x] GitHub Actions CI running the test suite

## `GET /v1/teams/next-game`
Returns the next upcoming game for each requested team, enriched with venue, weather, consensus spread, and the model's ATS prediction.

```bash
GET /v1/teams/next-game?team_ids=57,2579
```

Each game's season comes from the game itself, not the calendar year, so January bowl and playoff games still show up. Conferences are the ones each team played in that season.

If the model file hasn't been loaded, the `prediction` field is omitted but the rest of the response still works.

## Next Steps
- [ ] Add additional functions to the chat endpoint
- [ ] Build out logging and expose specs
- [ ] Docker / similar
- [ ] Stretch: Allow support for retrieving realtime game information to support push notifications

## Tech
- FastAPI and Pydantic
- OpenAI GPT-4 for natural language interface
- scikit-learn Pipeline (TargetEncoder + RandomForest) loaded via joblib
- Async HTTP requests using httpx
- File-based caching

