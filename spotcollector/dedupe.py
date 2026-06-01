from __future__ import annotations

import hashlib

from .domain import ParsedSpot, normalize_callsign


def build_dedupe_hash(
    spot: ParsedSpot,
    window_seconds: int = 60,
    frequency_round_khz: float = 0.1,
) -> str:
    if window_seconds <= 0:
        raise ValueError("window_seconds must be positive")
    if frequency_round_khz <= 0:
        raise ValueError("frequency_round_khz must be positive")

    timestamp = spot.spotted_at or spot.received_at
    bucket = int(timestamp.timestamp() // window_seconds) * window_seconds
    rounded_frequency = round(spot.frequency_khz / frequency_round_khz) * frequency_round_khz
    mode = (spot.mode or "").upper()
    key = "|".join(
        [
            normalize_callsign(spot.spotter_callsign),
            normalize_callsign(spot.spotted_callsign),
            f"{rounded_frequency:.3f}",
            str(bucket),
            mode,
        ]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

