from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    MSSQL_HOST: str = "localhost"
    MSSQL_PORT: int = 1433
    MSSQL_DATABASE: str = "identity"
    MSSQL_USER: str = "sa"
    MSSQL_PASSWORD: str

    JWT_SECRET_KEY: str
    JWT_ISSUER: str = "ananda-identity"
    JWT_AUDIENCE: str = "ananda"
    JWT_EXPIRE_HOURS: int = 8

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="mssql+pyodbc",
            username=self.MSSQL_USER,
            password=self.MSSQL_PASSWORD,
            host=self.MSSQL_HOST,
            port=self.MSSQL_PORT,
            database=self.MSSQL_DATABASE,
            query={
                "driver": "ODBC Driver 18 for SQL Server",
                "TrustServerCertificate": "yes",
            },
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
