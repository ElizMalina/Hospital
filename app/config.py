from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5433/hospital"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    telegram_bot_token: str | None = None 
    telegram_chat_id: str | None = None  

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()