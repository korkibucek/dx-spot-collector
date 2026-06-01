from __future__ import annotations

from datetime import datetime, timedelta, timezone


def parse_time_value(value: str | None) -> datetime | None:
    if value is None or value == "":
        return None

    text = value.strip()
    if not text:
        return None

    lowered = text.lower()
    if lowered[-1:] in {"m", "h", "d"} and lowered[:-1].isdigit():
        amount = int(lowered[:-1])
        unit = lowered[-1]
        if unit == "m":
            return datetime.now(timezone.utc) - timedelta(minutes=amount)
        if unit == "h":
            return datetime.now(timezone.utc) - timedelta(hours=amount)
        return datetime.now(timezone.utc) - timedelta(days=amount)

    if lowered.endswith("z"):
        text = text[:-1] + "+00:00"

    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)

