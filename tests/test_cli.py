import json

import pytest

from tech_pulse import cli
from tech_pulse.sources import FetchResult, SOURCES, parse_lobsters


@pytest.fixture
def fake_fetch(monkeypatch, fixture_html):
    stories = parse_lobsters(fixture_html("lobsters.html"))

    def _fake(source, session=None, timeout=None):
        if source.key == "slashdot":
            return FetchResult(source, None, [], "Request failed: offline")
        return FetchResult(source, 200, list(stories))
    monkeypatch.setattr(cli, "fetch_source", _fake)


def test_cli_json_to_stdout(fake_fetch, capsys):
    assert cli.main(["-f", "json", "-s", "lobsters"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["total_stories"] == 2


def test_cli_both_writes_files(fake_fetch, tmp_path):
    base = tmp_path / "out" / "digest"
    assert cli.main(["-f", "both", "-o", str(base)]) == 0
    assert (tmp_path / "out" / "digest.md").read_text().startswith("# Tech Pulse Digest")
    assert json.loads((tmp_path / "out" / "digest.json").read_text())["summary"]["sources_ok"] == 2


def test_cli_all_sources_failed_returns_1(fake_fetch, capsys):
    assert cli.main(["-s", "slashdot"]) == 1


def test_cli_rejects_unknown_source():
    with pytest.raises(SystemExit):
        cli.main(["-s", "reddit"])
