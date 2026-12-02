from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="auth/.env", env_prefix="AUTH_")

    google_client_id: str
    google_client_secret: str
    google_redirect_uri: str