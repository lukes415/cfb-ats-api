from pydantic import BaseSettings
from datetime import datetime
from pathlib import Path

START_TIME = datetime.now()
TEAMS_FILE = Path("reference_data/all_teams.json")
VENUES_FILE = Path("reference_data/all_venues.json")

# Default path to the exported sklearn Pipeline from cfb-ats-data: the sibling
# repo's models/ directory, for local dev. Set MODEL_PATH in the environment or
# in .env if the repos live in different locations.
DEFAULT_MODEL_PATH = Path("../cfb-ats-data/models/cfb_ats_model.joblib")

class Settings(BaseSettings):
    cfbd_base_url: str = "https://api.collegefootballdata.com"
    cfbd_api_key: str
    openai_api_key: str
    now: datetime = datetime.now()

    # Feature flag: set to false in .env to disable predictions even if the model
    # file is present — useful during development or after a bad model retrain.
    predictions_enabled: bool = True

    # Read from MODEL_PATH (env var or .env); see DEFAULT_MODEL_PATH above.
    model_path: Path = DEFAULT_MODEL_PATH

    class Config:
        env_file = ".env"

settings = Settings()
MODEL_PATH = settings.model_path