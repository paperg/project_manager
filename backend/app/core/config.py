from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Project Manager API"
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "pmdb"
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    # When false, API refuses task/project/user deletes (production: add/update only).
    allow_data_deletes: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
