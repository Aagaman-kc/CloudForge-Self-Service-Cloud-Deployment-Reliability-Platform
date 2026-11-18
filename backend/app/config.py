from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CF_", extra="ignore")

    service_name: str = "cloudforge"
    service_version: str = "1.0.0"
    database_url: str | None = None


settings = Settings()

