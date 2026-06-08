from functools import lru_cache
from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings:
    def __init__(self) -> None:
        self.database_url = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/zoom_cost_app",
        )
        self.app_title = "Zoom Cost Explorer"


@lru_cache
def get_settings() -> Settings:
    return Settings()
