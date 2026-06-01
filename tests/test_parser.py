from datetime import datetime, timezone

import pytest

from spotcollector.parser import SpotParseError, parse_dx_spot


def test_parse_common_dx_spot_line() -> None:
    received_at = datetime(2026, 6, 1, 19, 30, tzinfo=timezone.utc)

    spot = parse_dx_spot(
        "DX de EA7XYZ: 14074.0 ZB2TT FT8 strong signal 1922Z",
        "cluster-a",
        received_at=received_at,
    )

    assert spot.spotter_callsign == "EA7XYZ"
    assert spot.spotted_callsign == "ZB2TT"
    assert spot.frequency_khz == 14074.0
    assert spot.band == "20M"
    assert spot.mode == "FT8"
    assert spot.comment == "FT8 strong signal 1922Z"
    assert spot.spotted_at == datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc)
    assert spot.source_cluster == "cluster-a"


def test_parse_line_with_spacing_and_cw_mode() -> None:
    spot = parse_dx_spot(
        "  DX de K1ABC:  21025.5 JA1XYZ CW 599  ",
        "cluster-b",
        received_at=datetime(2026, 6, 1, 19, 30, tzinfo=timezone.utc),
    )

    assert spot.spotter_callsign == "K1ABC"
    assert spot.spotted_callsign == "JA1XYZ"
    assert spot.band == "15M"
    assert spot.mode == "CW"


def test_parse_rejects_non_spot_line() -> None:
    with pytest.raises(SpotParseError):
        parse_dx_spot("Welcome to DX Spider", "cluster-a")

