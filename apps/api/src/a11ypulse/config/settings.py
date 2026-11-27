from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração da API e dos workers. Segredos vêm só do ambiente."""

    model_config = SettingsConfigDict(
        extra="ignore",
        populate_by_name=True,
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
    )

    service_name: str = "a11ypulse-api"
    environment: str = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["console", "json"] = "console"
    database_url: str
    redis_url: str
    web_origin: str = "http://localhost:3000"
    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str | None = None
    dd_service: str | None = None
    dd_env: str | None = None
    dd_version: str | None = None

    # Política do Scan Orchestrator (ADR 0012).
    scan_max_retries: int = 3
    scan_retry_backoff_seconds: int = 5
    scan_retry_backoff_max_seconds: int = 60
    scan_job_time_limit_seconds: int = 300
    scan_job_soft_time_limit_seconds: int = 240
    scan_result_expires_seconds: int = 3600

    @model_validator(mode="after")
    def validate_scan_policy(self) -> Settings:
        limits = {
            "scan_max_retries": self.scan_max_retries,
            "scan_retry_backoff_seconds": self.scan_retry_backoff_seconds,
            "scan_retry_backoff_max_seconds": self.scan_retry_backoff_max_seconds,
            "scan_job_time_limit_seconds": self.scan_job_time_limit_seconds,
            "scan_job_soft_time_limit_seconds": self.scan_job_soft_time_limit_seconds,
            "scan_result_expires_seconds": self.scan_result_expires_seconds,
        }
        negative = [name for name, value in limits.items() if value < 0]
        if negative:
            raise ValueError(f"Configurações negativas não são permitidas: {', '.join(negative)}")
        if self.scan_job_soft_time_limit_seconds == 0 or (
            self.scan_job_soft_time_limit_seconds >= self.scan_job_time_limit_seconds
        ):
            raise ValueError("scan_job_soft_time_limit_seconds deve ser menor que o limite duro")
        if self.scan_retry_backoff_seconds > self.scan_retry_backoff_max_seconds:
            raise ValueError("scan_retry_backoff_seconds não pode exceder o teto de backoff")
        return self

    @field_validator(
        "otel_exporter_otlp_endpoint",
        "dd_service",
        "dd_env",
        "dd_version",
        mode="before",
    )
    @classmethod
    def empty_string_is_none(cls, value: object) -> object:
        if value == "":
            return None
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    # Os campos obrigatórios vêm do ambiente. O Pyright não enxerga essa fonte.
    return Settings()  # type: ignore[call-arg]
