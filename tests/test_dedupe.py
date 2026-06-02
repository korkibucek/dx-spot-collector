from datetime import datetime, timezone

from spotcollector.dedupe import build_dedupe_hash
from spotcollector.domain import ParsedSpot


def make_spot(received_second: int, frequency: float = 14074.04, minute: int = 22) -> ParsedSpot:
    return ParsedSpot(
        spotter_callsign="ea7xyz",
        spotted_callsign="zb2tt",
        frequency_khz=frequency,
        band="20M",
        mode="FT8",
        comment="FT8 strong",
        source_cluster="cluster-a",
        raw_line="DX de EA7XYZ: 14074.0 ZB2TT FT8 strong",
        received_at=datetime(2026, 6, 1, 19, minute, received_second, tzinfo=timezone.utc),
    )


def test_dedupe_hash_stable_for_same_bucket_and_rounded_frequency() -> None:
    first = build_dedupe_hash(make_spot(1), window_seconds=60, frequency_round_khz=0.1)
    second = build_dedupe_hash(make_spot(45, frequency=14074.05), window_seconds=60, frequency_round_khz=0.1)

    assert first == second


def test_dedupe_hash_changes_across_time_bucket() -> None:
    first = build_dedupe_hash(make_spot(1), window_seconds=60)
    second = build_dedupe_hash(make_spot(1, minute=23), window_seconds=60)

    assert first != second
