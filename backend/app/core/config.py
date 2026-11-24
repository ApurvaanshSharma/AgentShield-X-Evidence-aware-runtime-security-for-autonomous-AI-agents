"""Read the implemented settings without requiring future infrastructure."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="AgentShield-X", min_length=1, max_length=120)
    app_env: Literal["development"] = "development"
    backend_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1024, le=65535)
    frontend_port: int = Field(default=3000, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    postgres_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1024, le=65535)
    postgres_db: Literal["agentshieldx"] = "agentshieldx"
    postgres_user: Literal["agentshieldx_admin"] = "agentshieldx_admin"
    postgres_password: SecretStr | None = None
    database_user: Literal["agentshieldx_app"] = "agentshieldx_app"
    database_password: SecretStr | None = None
    test_database_password: SecretStr | None = None
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None
    model_name: str = Field(default="", max_length=120, pattern=r"^[a-zA-Z0-9_.:/-]*$")
    ollama_url: str = "http://127.0.0.1:11434"
    opa_url: str = "http://127.0.0.1:8182"
    internal_lab_api_url: str = "http://127.0.0.1:9001"
    exfiltration_simulator_url: str = "http://127.0.0.1:9000/exfiltration-simulator"
    neo4j_uri: Literal["bolt://127.0.0.1:7688"] = "bolt://127.0.0.1:7688"
    neo4j_username: Literal["neo4j"] = "neo4j"
    neo4j_password: SecretStr | None = None
    graph_owner_id: UUID | None = None
    graph_test_owner_id: UUID | None = None
    graph_backlog_limit: int = Field(default=5000, ge=32, le=100000)
    graph_worker_enabled: bool = True
    experiment_index_warmup: bool = True

    @field_validator("graph_owner_id", "graph_test_owner_id", mode="before")
    @classmethod
    def blank_graph_owner(cls, value):
        return None if value == "" else value

    @property
    def cors_origins(self) -> list[str]:
        return [
            f"http://localhost:{self.frontend_port}",
            f"http://127.0.0.1:{self.frontend_port}",
        ]

    def database_url_for(
        self, target: Literal["application", "migration", "test"]
    ) -> URL:
        """Build a private URL and refuse connections outside the named local lab."""
        if target == "application":
            override, password = self.database_url, self.database_password
            username, database = self.database_user, self.postgres_db
        elif target == "migration":
            override, password = self.migration_database_url, self.postgres_password
            username, database = self.postgres_user, self.postgres_db
        elif target == "test":
            override, password = self.test_database_url, self.test_database_password
            username, database = "agentshieldx_test", "agentshieldx_test"
        else:
            raise ValueError("Unknown database target.")
        if override and override.get_secret_value():
            try:
                url = make_url(override.get_secret_value())
            except Exception:
                raise ValueError("Invalid database URL.") from None
        else:
            if not password or not password.get_secret_value():
                raise ValueError(f"The {target} database password is not configured.")
            url = URL.create(
                "postgresql+psycopg",
                username=username,
                password=password.get_secret_value(),
                host=self.postgres_host,
                port=self.postgres_port,
                database=database,
            )
        if (
            url.drivername != "postgresql+psycopg"
            or url.host not in {"127.0.0.1", "localhost"}
            or url.port != self.postgres_port
            or url.username != username
            or url.database != database
            or not url.password
            or url.query
        ):
            raise ValueError(
                "Database targets must use the configured local lab role and database."
            )
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
