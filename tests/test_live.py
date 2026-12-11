"""Acceptance test 1: live fetch from each source returns HTTP 200 and parses.

Requires internet access. Skip with ``TECH_PULSE_OFFLINE=1`` or ``-m "not network"``.
"""
import pytest

from tech_pulse.sources import SOURCES, fetch, fetch_source


@pytest.mark.network
@pytest.mark.parametrize("key", sorted(SOURCES))
def test_source_returns_http_200_and_parses(key):
    source = SOURCES[key]
    resp = fetch(source.url)
    assert resp.status_code == 200
    stories = source.parser(resp.text)
    assert len(stories) >= 5, f"{source.name}: parser found {len(stories)} stories; layout may have changed"
    assert all(s.title and s.url.startswith("http") for s in stories)


@pytest.mark.network
def test_fetch_source_end_to_end():
    result = fetch_source(SOURCES["hackernews"])
    assert result.ok, result.error
    assert result.status_code == 200
