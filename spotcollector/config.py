from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return default if value is None or value == "" else value


def _env_int(name: str, default: int) -> int:
    value = _env(name, str(default))
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _env_float(name: str, default: float) -> float:
    value = _env(name, str(default))
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    sources_file: str
    collector_callsign: str
    dedupe_window_seconds: int
    dedupe_frequency_round_khz: float
    api_host: str
    api_port: int
    cli_host: str
    cli_port: int
    collector_health_host: str
    collector_health_port: int
    query_default_limit: int
    query_max_limit: int
    api_rate_limit_per_minute: int
    log_level: str
    data_retention_days: int


@dataclass(frozen=True, slots=True)
class SourceConfig:
    name: str
    host: str
    port: int
    username: str
    enabled: bool = True
    init_commands: tuple[str, ...] = ()


def build_database_url() -> str:
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit

    user = _env("POSTGRES_USER", _env("DB_USER", "dxspots"))
    password = _env("POSTGRES_PASSWORD", _env("DB_PASSWORD", "dxspots"))
    host = _env("DB_HOST", "localhost")
    port = _env_int("DB_PORT", 5432)
    db_name = _env("POSTGRES_DB", _env("DB_NAME", "dxspots"))
    return f"postgresql://{user}:{password}@{host}:{port}/{db_name}"


def load_settings() -> Settings:
    return Settings(
        database_url=build_database_url(),
        sources_file=_env("SOURCES_FILE", "config/sources.yaml"),
        collector_callsign=_env("COLLECTOR_CALLSIGN", "ZB2TT").upper(),
        dedupe_window_seconds=_env_int("DEDUPE_WINDOW_SECONDS", 60),
        dedupe_frequency_round_khz=_env_float("DEDUPE_FREQUENCY_ROUND_KHZ", 0.1),
        api_host=_env("API_HOST", "0.0.0.0"),
        api_port=_env_int("API_PORT", 8080),
        cli_host=_env("CLI_HOST", "0.0.0.0"),
        cli_port=_env_int("CLI_PORT", 5959),
        collector_health_host=_env("COLLECTOR_HEALTH_HOST", "0.0.0.0"),
        collector_health_port=_env_int("COLLECTOR_HEALTH_PORT", 8081),
        query_default_limit=_env_int("QUERY_DEFAULT_LIMIT", 50),
        query_max_limit=_env_int("QUERY_MAX_LIMIT", 500),
        api_rate_limit_per_minute=_env_int("API_RATE_LIMIT_PER_MINUTE", 120),
        log_level=_env("LOG_LEVEL", "INFO").upper(),
        data_retention_days=_env_int("DATA_RETENTION_DAYS", 0),
    )


def load_sources(path: str | Path, default_username: str) -> list[SourceConfig]:
    source_path = Path(path)
    if not source_path.exists():
        raise FileNotFoundError(f"source config not found: {source_path}")

    with source_path.open("r", encoding="utf-8") as handle:
        payload: dict[str, Any] = yaml.safe_load(handle) or {}

    username_default = str(payload.get("default_username") or default_username).upper()
    raw_sources = payload.get("sources")
    if not isinstance(raw_sources, list):
        raise ValueError("sources config must contain a 'sources' list")

    sources: list[SourceConfig] = []
    names: set[str] = set()
    for item in raw_sources:
        if not isinstance(item, dict):
            raise ValueError("each source must be a mapping")
        name = str(item.get("name") or "").strip()
        host = str(item.get("host") or "").strip()
        if not name or not host:
            raise ValueError("each source requires name and host")
        if name in names:
            raise ValueError(f"duplicate source name: {name}")
        names.add(name)
        port = int(item.get("port") or 23)
        init_commands_raw = item.get("init_commands") or []
        if not isinstance(init_commands_raw, list):
            raise ValueError(f"init_commands for {name} must be a list")
        sources.append(
            SourceConfig(
                name=name,
                host=host,
                port=port,
                username=str(item.get("username") or username_default).upper(),
                enabled=bool(item.get("enabled", True)),
                init_commands=tuple(str(command) for command in init_commands_raw),
            )
        )

    enabled_count = sum(1 for source in sources if source.enabled)
    if enabled_count == 0:
        raise ValueError("at least one DX cluster source must be enabled")
    return sources

