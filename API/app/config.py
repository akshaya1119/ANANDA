import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    def __init__(self) -> None:
        self.PG_HOST: str = os.getenv("PG_HOST", "127.0.0.1")
        self.PG_PORT: int = int(os.getenv("PG_PORT", "5432"))
        self.PG_DATABASE: str = os.getenv("PG_DATABASE", "ananda")
        self.PG_USER: str = os.getenv("PG_USER", "postgres")
        self.PG_PASSWORD: str = os.getenv("PG_PASSWORD", "postgres")

        env_db_url = os.getenv("DATABASE_URL")
        if env_db_url and env_db_url.strip():
            self.DATABASE_URL = env_db_url.strip()
        else:
            self.DATABASE_URL = URL.create(
                drivername="postgresql+psycopg2",
                username=self.PG_USER,
                password=self.PG_PASSWORD,
                host=self.PG_HOST,
                port=self.PG_PORT,
                database=self.PG_DATABASE,
            )

        self.JWT_ISSUER: str = os.getenv("JWT_ISSUER", "https://localhost:7247/")
        self.JWT_AUDIENCE: str = os.getenv("JWT_AUDIENCE", "https://localhost:7247/")
        self.JWT_SECRET_KEY: str = os.getenv(
            "JWT_SECRET_KEY",
            "your-secret-key-of-at-least-32-characters-length-for-256-bits",
        )
        self.JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "24"))

        self.FLAP_IMAGES_BASE_PATH: str = os.getenv(
            "FLAP_IMAGES_BASE_PATH", r"Z:\NEP_SEM_V_24_28"
        )
        self.API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
        self.API_PORT: int = int(os.getenv("API_PORT", "5131"))


@lru_cache()
def get_settings() -> Settings:
    return Settings()
