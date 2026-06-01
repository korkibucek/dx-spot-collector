from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from spotcollector.api import create_app
from spotcollector.config import Settings


@dataclass
class FakeDatabase:
    filters: list[Any] = field(default_factory=list)

    async def health(self) -> bool:
        return True

    async def recent_spots(self, limit: int, offset: int = 0) -> list[dict[str, Any]]:
        return [fake_spot()]

    async def search_spots(self, filters: Any, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        self.filters.append((filters, limit, offset))
        return [fake_spot()]

    async def stats(self) -> dict[str, Any]:
        return {
            "total_spots": 1,
            "spots_last_hour": 1,
            "spots_last_24h": 1,
            "newest_received_at": datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc),
            "sources": [],
            "bands": [],
            "parse_failures": {"total": 0, "last_hour": 0},
        }


def fake_settings() -> Settings:
    return Settings(
        database_url="postgresql://example",
        sources_file="config/sources.yaml",
        collector_callsign="ZB2TT",
        dedupe_window_seconds=60,
        dedupe_frequency_round_khz=0.1,
        api_host="0.0.0.0",
        api_port=8080,
        cli_host="0.0.0.0",
        cli_port=5959,
        collector_health_host="0.0.0.0",
        collector_health_port=8081,
        query_default_limit=50,
        query_max_limit=100,
        api_rate_limit_per_minute=0,
        log_level="INFO",
        data_retention_days=0,
    )


def fake_spot() -> dict[str, Any]:
    return {
        "id": 1,
        "dedupe_hash": "abc",
        "spotter_callsign": "EA7XYZ",
        "spotted_callsign": "ZB2TT",
        "frequency_khz": 14074.0,
        "band": "20M",
        "mode": "FT8",
        "comment": "strong",
        "first_source_cluster": "cluster-a",
        "source_clusters": ["cluster-a"],
        "raw_line": "DX de EA7XYZ: 14074.0 ZB2TT FT8 strong",
        "spotted_at": None,
        "received_at": datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc),
        "created_at": datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc),
    }


def test_health_endpoint() -> None:
    app = create_app(settings=fake_settings(), db=FakeDatabase(), manage_db=False)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": True}


def test_search_endpoint_clamps_limit_and_parses_since() -> None:
    db = FakeDatabase()
    app = create_app(settings=fake_settings(), db=db, manage_db=False)

    with TestClient(app) as client:
        response = client.get("/spots/search?callsign=zb2tt&since=1h&limit=999")

    assert response.status_code == 200
    filters, limit, offset = db.filters[0]
    assert filters.callsign == "zb2tt"
    assert filters.since is not None
    assert limit == 100
    assert offset == 0

