from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    VKSU_MSSQL_HOST: str = "localhost"
    VKSU_MSSQL_PORT: int = 1433
    VKSU_MSSQL_DATABASE: str = "DB_VKSU"
    VKSU_MSSQL_USER: str = "sa"
    VKSU_MSSQL_PASSWORD: str

    IDENTITY_SERVICE_BASE_URL: str = "http://localhost:8001"

    @property
    def UNIVERSITIES(self) -> dict[str, URL]:
        return {
            "VKSU": URL.create(
                drivername="mssql+pyodbc",
                username=self.VKSU_MSSQL_USER,
                password=self.VKSU_MSSQL_PASSWORD,
                host=self.VKSU_MSSQL_HOST,
                port=self.VKSU_MSSQL_PORT,
                database=self.VKSU_MSSQL_DATABASE,
                query={
                    "driver": "ODBC Driver 18 for SQL Server",
                    "TrustServerCertificate": "yes",
                },
            ),
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
