from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


BANDS_KHZ: tuple[tuple[float, float, str], ...] = (
    (135.7, 137.8, "2200M"),
    (472.0, 479.0, "630M"),
    (1800.0, 2000.0, "160M"),
    (3500.0, 4000.0, "80M"),
    (5330.0, 5405.0, "60M"),
    (7000.0, 7300.0, "40M"),
    (10100.0, 10150.0, "30M"),
    (14000.0, 14350.0, "20M"),
    (18068.0, 18168.0, "17M"),
    (21000.0, 21450.0, "15M"),
    (24890.0, 24990.0, "12M"),
    (28000.0, 29700.0, "10M"),
    (50000.0, 54000.0, "6M"),
    (70000.0, 70500.0, "4M"),
    (144000.0, 148000.0, "2M"),
    (222000.0, 225000.0, "1.25M"),
    (420000.0, 450000.0, "70CM"),
    (902000.0, 928000.0, "33CM"),
    (1240000.0, 1300000.0, "23CM"),
)


MODE_TOKENS = {
    "CW",
    "SSB",
    "USB",
    "LSB",
    "AM",
    "FM",
    "RTTY",
    "PSK",
    "PSK31",
    "PSK63",
    "FT8",
    "FT4",
    "JT65",
    "JT9",
    "JS8",
    "Q65",
    "MSK144",
    "WSPR",
    "SSTV",
    "DIGI",
    "DIGITAL",
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_callsign(value: str) -> str:
    return value.strip().strip(":,;").upper()


def infer_band(frequency_khz: float) -> str | None:
    for lower, upper, band in BANDS_KHZ:
        if lower <= frequency_khz <= upper:
            return band
    return None


@dataclass(slots=True)
class ParsedSpot:
    spotter_callsign: str
    spotted_callsign: str
    frequency_khz: float
    band: str | None
    mode: str | None
    comment: str
    source_cluster: str
    raw_line: str
    received_at: datetime
    spotted_at: datetime | None = None
    dedupe_hash: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

