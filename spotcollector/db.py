from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

import asyncpg

from .domain import ParsedSpot, normalize_callsign


@dataclass(slots=True)
class SpotFilters:
    callsign: str | None = None
    spotter: str | None = None
    band: str | None = None
    mode: str | None = None
    source: str | None = None
    since: datetime | None = None
    until: datetime | None = None
    min_frequency: float | None = None
    max_frequency: float | None = None


class Database:
    def __init__(self, dsn: str, min_size: int = 1, max_size: int = 10) -> None:
        self.dsn = dsn
        self.min_size = min_size
        self.max_size = max_size
        self.pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        if self.pool is None:
            self.pool = await asyncpg.create_pool(
                dsn=self.dsn,
                min_size=self.min_size,
                max_size=self.max_size,
                command_timeout=30,
            )

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    def _require_pool(self) -> asyncpg.Pool:
        if self.pool is None:
            raise RuntimeError("database pool is not connected")
        return self.pool

    async def health(self) -> bool:
        pool = self._require_pool()
        try:
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False

    async def record_spot(self, spot: ParsedSpot) -> int:
        pool = self._require_pool()
        if not spot.dedupe_hash:
            raise ValueError("spot.dedupe_hash is required before database insert")

        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    INSERT INTO spots (
                        dedupe_hash,
                        spotter_callsign,
                        spotted_callsign,
                        frequency_khz,
                        band,
                        mode,
                        comment,
                        first_source_cluster,
                        source_clusters,
                        raw_line,
                        spotted_at,
                        received_at,
                        normalized_payload
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, ARRAY[$8]::text[],
                        $9, $10, $11, $12::jsonb
                    )
                    ON CONFLICT (dedupe_hash) DO UPDATE SET
                        source_clusters = (
                            SELECT array_agg(DISTINCT source_name ORDER BY source_name)
                            FROM unnest(spots.source_clusters || EXCLUDED.source_clusters)
                                AS merged(source_name)
                        ),
                        updated_at = now()
                    RETURNING id
                    """,
                    spot.dedupe_hash,
                    spot.spotter_callsign,
                    spot.spotted_callsign,
                    Decimal(str(spot.frequency_khz)),
                    spot.band,
                    spot.mode,
                    spot.comment,
                    spot.source_cluster,
                    spot.raw_line,
                    spot.spotted_at,
                    spot.received_at,
                    json.dumps(spot.metadata),
                )
                spot_id = int(row["id"])
                await conn.execute(
                    """
                    INSERT INTO spot_source_sightings (
                        spot_id,
                        source_cluster,
                        first_seen_at,
                        last_seen_at,
                        seen_count,
                        last_raw_line
                    )
                    VALUES ($1, $2, $3, $3, 1, $4)
                    ON CONFLICT (spot_id, source_cluster) DO UPDATE SET
                        last_seen_at = EXCLUDED.last_seen_at,
                        seen_count = spot_source_sightings.seen_count + 1,
                        last_raw_line = EXCLUDED.last_raw_line
                    """,
                    spot_id,
                    spot.source_cluster,
                    spot.received_at,
                    spot.raw_line,
                )
                return spot_id

    async def record_parse_failure(
        self, source_cluster: str, raw_line: str, reason: str, received_at: datetime
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO parse_failures (source_cluster, raw_line, reason, received_at)
                VALUES ($1, $2, $3, $4)
                """,
                source_cluster,
                raw_line,
                reason,
                received_at,
            )

    async def recent_spots(self, limit: int, offset: int = 0) -> list[dict[str, Any]]:
        return await self.search_spots(SpotFilters(), limit=limit, offset=offset)

    async def search_spots(
        self, filters: SpotFilters, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        pool = self._require_pool()
        clauses: list[str] = []
        params: list[Any] = []

        def add_clause(sql: str, value: Any) -> None:
            params.append(value)
            clauses.append(sql.format(f"${len(params)}"))

        if filters.callsign:
            callsign = normalize_callsign(filters.callsign)
            add_clause("(spotted_callsign = {0} OR spotter_callsign = {0})", callsign)
        if filters.spotter:
            add_clause("spotter_callsign = {0}", normalize_callsign(filters.spotter))
        if filters.band:
            add_clause("band = {0}", filters.band.upper())
        if filters.mode:
            add_clause("mode = {0}", filters.mode.upper())
        if filters.source:
            add_clause("{0} = ANY(source_clusters)", filters.source)
        if filters.since:
            add_clause("received_at >= {0}", filters.since)
        if filters.until:
            add_clause("received_at <= {0}", filters.until)
        if filters.min_frequency is not None:
            add_clause("frequency_khz >= {0}", Decimal(str(filters.min_frequency)))
        if filters.max_frequency is not None:
            add_clause("frequency_khz <= {0}", Decimal(str(filters.max_frequency)))

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend([limit, offset])
        limit_ref = f"${len(params) - 1}"
        offset_ref = f"${len(params)}"
        query = f"""
            SELECT
                id,
                dedupe_hash,
                spotter_callsign,
                spotted_callsign,
                frequency_khz,
                band,
                mode,
                comment,
                first_source_cluster,
                source_clusters,
                raw_line,
                spotted_at,
                received_at,
                created_at,
                updated_at
            FROM spots
            {where}
            ORDER BY COALESCE(spotted_at, received_at) DESC, id DESC
            LIMIT {limit_ref} OFFSET {offset_ref}
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
        return [row_to_dict(row) for row in rows]

    async def stats(self) -> dict[str, Any]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            totals = await conn.fetchrow(
                """
                SELECT
                    count(*)::bigint AS total_spots,
                    count(*) FILTER (WHERE received_at >= now() - interval '1 hour')::bigint
                        AS spots_last_hour,
                    count(*) FILTER (WHERE received_at >= now() - interval '24 hours')::bigint
                        AS spots_last_24h,
                    max(received_at) AS newest_received_at
                FROM spots
                """
            )
            by_source = await conn.fetch(
                """
                SELECT
                    source_cluster,
                    sum(seen_count)::bigint AS sightings,
                    max(last_seen_at) AS last_seen_at
                FROM spot_source_sightings
                GROUP BY source_cluster
                ORDER BY sightings DESC, source_cluster ASC
                LIMIT 50
                """
            )
            by_band = await conn.fetch(
                """
                SELECT band, count(*)::bigint AS spots
                FROM spots
                WHERE band IS NOT NULL
                GROUP BY band
                ORDER BY spots DESC, band ASC
                """
            )
            failures = await conn.fetchrow(
                """
                SELECT
                    count(*)::bigint AS total_parse_failures,
                    count(*) FILTER (WHERE received_at >= now() - interval '1 hour')::bigint
                        AS parse_failures_last_hour
                FROM parse_failures
                """
            )

        return {
            "total_spots": int(totals["total_spots"]),
            "spots_last_hour": int(totals["spots_last_hour"]),
            "spots_last_24h": int(totals["spots_last_24h"]),
            "newest_received_at": totals["newest_received_at"],
            "sources": [
                {
                    "source_cluster": row["source_cluster"],
                    "sightings": int(row["sightings"]),
                    "last_seen_at": row["last_seen_at"],
                }
                for row in by_source
            ],
            "bands": [{"band": row["band"], "spots": int(row["spots"])} for row in by_band],
            "parse_failures": {
                "total": int(failures["total_parse_failures"]),
                "last_hour": int(failures["parse_failures_last_hour"]),
            },
        }

    async def list_sources(self) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    source_cluster,
                    sum(seen_count)::bigint AS sightings,
                    min(first_seen_at) AS first_seen_at,
                    max(last_seen_at) AS last_seen_at
                FROM spot_source_sightings
                GROUP BY source_cluster
                ORDER BY source_cluster ASC
                """
            )
        return [
            {
                "source_cluster": row["source_cluster"],
                "sightings": int(row["sightings"]),
                "first_seen_at": row["first_seen_at"],
                "last_seen_at": row["last_seen_at"],
            }
            for row in rows
        ]


def row_to_dict(row: asyncpg.Record) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "dedupe_hash": row["dedupe_hash"],
        "spotter_callsign": row["spotter_callsign"],
        "spotted_callsign": row["spotted_callsign"],
        "frequency_khz": float(row["frequency_khz"]),
        "band": row["band"],
        "mode": row["mode"],
        "comment": row["comment"],
        "first_source_cluster": row["first_source_cluster"],
        "source_clusters": list(row["source_clusters"] or []),
        "raw_line": row["raw_line"],
        "spotted_at": row["spotted_at"],
        "received_at": row["received_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }

