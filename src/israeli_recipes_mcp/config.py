"""Runtime settings, overridable via env vars prefixed IRM_ (or a .env file)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="IRM_", env_file=".env", extra="ignore")

    db_path: Path = Path("data/recipes.db")
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )
    http_timeout: float = 60.0  # some blog sitemaps are slow
    crawl_concurrency: int = 4
    crawl_delay_seconds: float = 0.5
    # Fetch & index a recipe live when get_recipe is asked for a URL not yet in the DB.
    live_fetch: bool = True


settings = Settings()
