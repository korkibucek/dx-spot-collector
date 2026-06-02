CREATE TABLE IF NOT EXISTS spots (
    id BIGSERIAL PRIMARY KEY,
    dedupe_hash TEXT NOT NULL UNIQUE,
    spotter_callsign TEXT NOT NULL,
    spotted_callsign TEXT NOT NULL,
    frequency_khz NUMERIC(12, 3) NOT NULL,
    band TEXT,
    mode TEXT,
    comment TEXT NOT NULL DEFAULT '',
    first_source_cluster TEXT NOT NULL,
    source_clusters TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    raw_line TEXT NOT NULL,
    spotted_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    normalized_payload JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS spot_source_sightings (
    spot_id BIGINT NOT NULL REFERENCES spots(id) ON DELETE CASCADE,
    source_cluster TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    seen_count BIGINT NOT NULL DEFAULT 1,
    last_raw_line TEXT NOT NULL,
    PRIMARY KEY (spot_id, source_cluster)
);

CREATE TABLE IF NOT EXISTS parse_failures (
    id BIGSERIAL PRIMARY KEY,
    source_cluster TEXT NOT NULL,
    raw_line TEXT NOT NULL,
    reason TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_spots_received_at ON spots (received_at DESC);
CREATE INDEX IF NOT EXISTS idx_spots_spotted_at ON spots (spotted_at DESC);
CREATE INDEX IF NOT EXISTS idx_spots_spotted_callsign ON spots (spotted_callsign);
CREATE INDEX IF NOT EXISTS idx_spots_spotter_callsign ON spots (spotter_callsign);
CREATE INDEX IF NOT EXISTS idx_spots_band ON spots (band);
CREATE INDEX IF NOT EXISTS idx_spots_mode ON spots (mode);
CREATE INDEX IF NOT EXISTS idx_spots_frequency ON spots (frequency_khz);
CREATE INDEX IF NOT EXISTS idx_spots_source_clusters ON spots USING GIN (source_clusters);
CREATE INDEX IF NOT EXISTS idx_spot_source_sightings_source
    ON spot_source_sightings (source_cluster, last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_parse_failures_received_at ON parse_failures (received_at DESC);

