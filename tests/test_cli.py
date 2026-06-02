from datetime import datetime, timezone

from spotcollector.cli import format_spots, parse_cli_command


def test_parse_recent_command_with_limit() -> None:
    command = parse_cli_command("RECENT 25")

    assert command.action == "query"
    assert command.limit == 25


def test_parse_find_spotter_command() -> None:
    command = parse_cli_command("FIND SPOTTER ea7xyz")

    assert command.action == "query"
    assert command.filters.spotter == "ea7xyz"


def test_parse_invalid_command_returns_error() -> None:
    command = parse_cli_command("WAT")

    assert command.action == "error"
    assert "unknown command" in command.message


def test_format_spots_outputs_table() -> None:
    output = format_spots(
        [
            {
                "spotter_callsign": "EA7XYZ",
                "spotted_callsign": "ZB2TT",
                "frequency_khz": 14074.0,
                "band": "20M",
                "mode": "FT8",
                "comment": "strong signal",
                "received_at": datetime(2026, 6, 1, 19, 22, tzinfo=timezone.utc),
                "spotted_at": None,
            }
        ]
    )

    assert "EA7XYZ" in output
    assert "ZB2TT" in output
    assert "1 result." in output

