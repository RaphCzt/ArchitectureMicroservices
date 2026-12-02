from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "Todo API"
    log_level: str = "info"
    database_url: str = "sqlite:///./todos.db" 

    # Clé publique du service d'auth. Chemin relatif au dossier de lancement :
    # la racine du projet en local, /app dans le conteneur (montée par compose.yaml).
    jwt_public_key_path: str = "keys/public.pem"
