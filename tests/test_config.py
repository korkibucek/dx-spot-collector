from pathlib import Path

from spotcollector.config import load_sources


def test_load_sources_uses_default_username(tmp_path: Path) -> None:
    config = tmp_path / "sources.yaml"
    config.write_text(
        """
default_username: ZB2TT
sources:
  - name: cluster-a
    host: example.test
    port: 7300
  - name: cluster-b
    host: example2.test
    port: 23
    username: K1ABC
    enabled: false
""",
        encoding="utf-8",
    )

    sources = load_sources(config, default_username="N0CALL")

    assert len(sources) == 2
    assert sources[0].username == "ZB2TT"
    assert sources[0].enabled is True
    assert sources[1].username == "K1ABC"
    assert sources[1].enabled is False

