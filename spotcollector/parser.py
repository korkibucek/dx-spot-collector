from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .domain import MODE_TOKENS, ParsedSpot, infer_band, normalize_callsign, utc_now


ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
DX_SPOT_RE = re.compile(
    r"\bDX\s+de\s+(?P<spotter>[A-Z0-9/#.-]+):\s*"
    r"(?P<frequency>\d+(?:\.\d+)?)\s+"
    r"(?P<spotted>[A-Z0-9/#.-]+)\s*"
    r"(?P<comment>.*)$",
    re.IGNORECASE,
)
UTC_TIME_RE = re.compile(r"\b(?P<hour>[0-2]\d)(?P<minute>[0-5]\d)Z\b", re.IGNORECASE)


class SpotParseError(ValueError):
    """Raised when a line looks like a DX spot but cannot be parsed."""


def strip_control(text: str) -> str:
    cleaned = ANSI_RE.sub("", text)
    return cleaned.replace("\r", "").strip()


def detect_mode(comment: str) -> str | None:
    tokens = re.split(r"[^A-Za-z0-9]+", comment.upper())
    for token in tokens:
        if token in MODE_TOKENS:
            if token in {"USB", "LSB"}:
                return "SSB"
            if token == "DIGITAL":
                return "DIGI"
            return token
    return None


def parse_spotted_time(comment: str, received_at: datetime) -> datetime | None:
    match = UTC_TIME_RE.search(comment)
    if not match:
        return None

    hour = int(match.group("hour"))
    minute = int(match.group("minute"))
    if hour > 23:
        return None

    candidate = received_at.astimezone(timezone.utc).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )
    if candidate - received_at > timedelta(hours=2):
        candidate -= timedelta(days=1)
    return candidate


def parse_dx_spot(line: str, source_cluster: str, received_at: datetime | None = None) -> ParsedSpot:
    received_at = received_at or utc_now()
    raw_line = line.rstrip("\n")
    clean = strip_control(raw_line)

    match = DX_SPOT_RE.search(clean)
    if not match:
        raise SpotParseError("line does not match common DX spot format")

    frequency_khz = float(match.group("frequency"))
    comment = match.group("comment").strip()
    spotter = normalize_callsign(match.group("spotter"))
    spotted = normalize_callsign(match.group("spotted"))

    if not spotter or not spotted:
        raise SpotParseError("spotter or spotted callsign is empty")

    return ParsedSpot(
        spotter_callsign=spotter,
        spotted_callsign=spotted,
        frequency_khz=frequency_khz,
        band=infer_band(frequency_khz),
        mode=detect_mode(comment),
        comment=comment,
        source_cluster=source_cluster,
        raw_line=raw_line,
        received_at=received_at,
        spotted_at=parse_spotted_time(comment, received_at),
        metadata={},
    )

