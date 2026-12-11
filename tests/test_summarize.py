import json
from datetime import datetime, timezone

import requests

from tech_pulse.models import Story
from tech_pulse.render import to_json, to_markdown
from tech_pulse.sources import SOURCES, FetchResult, fetch_source, parse_hackernews, parse_lobsters
from tech_pulse.summarize import build_digest, rank_stories, tokenize, trending_keywords

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _results(fixture_html):
    return [
        FetchResult(SOURCES["hackernews"], 200, parse_hackernews(fixture_html("hackernews.html"))),
        FetchResult(SOURCES["lobsters"], 200, parse_lobsters(fixture_html("lobsters.html"))),
        FetchResult(SOURCES["slashdot"], None, [], "Request failed: boom"),
    ]


def test_tokenize_drops_stopwords_and_keeps_tech_terms():
    assert tokenize("Ask HN: How do you learn Rust and C++ in 2026?") == ["learn", "rust", "c++"]
    assert tokenize("Node.js vs. Deno") == ["node.js", "deno"]


def test_trending_keywords_counts_once_per_title():
    stories = [Story("x", "Rust Rust Rust", "u"), Story("x", "Rust and Go", "u"), Story("x", "Go fast", "u")]
    # ties broken alphabetically; "fast" (1 mention) is below min_count
    assert trending_keywords(stories) == [{"keyword": "go", "count": 2}, {"keyword": "rust", "count": 2}]


def test_rank_normalises_per_source():
    stories = [
        Story("A", "big", "u", score=1000, comments=0, rank=1),
        Story("A", "small", "u", score=10, comments=0, rank=2),
        Story("B", "medium", "u", score=50, comments=0, rank=1),
    ]
    ranked = [s.title for _, s in rank_stories(stories)]
    # B's top story is as "hot" as A's top story despite lower absolute points
    assert ranked.index("medium") < ranked.index("small")
    assert all(0 <= h <= 1 for h, _ in rank_stories(stories))


def test_rank_without_scores_uses_position():
    stories = [Story("S", f"t{i}", "u", rank=i) for i in range(1, 4)]
    assert [s.title for _, s in rank_stories(stories)] == ["t1", "t2", "t3"]


def test_build_digest_structure(fixture_html):
    digest = build_digest(_results(fixture_html), top_n=3, now=NOW)
    assert digest["generated_at"] == "2026-01-01T00:00:00+00:00"
    summary = digest["summary"]
    assert summary["total_stories"] == 5
    assert (summary["sources_ok"], summary["sources_total"]) == (2, 3)
    assert summary["trending_keywords"][0] == {"keyword": "rust", "count": 3}
    assert "Hottest:" in summary["headline"]
    assert len(digest["top_headlines"]) == 3
    assert digest["top_headlines"][0]["title"] == "Rust compiler gets 2x faster builds"
    failed = [s for s in digest["sources"] if not s["ok"]]
    assert failed[0]["key"] == "slashdot" and failed[0]["error"]


def test_render_json_roundtrip(fixture_html):
    digest = build_digest(_results(fixture_html), now=NOW)
    assert json.loads(to_json(digest)) == digest


def test_render_markdown(fixture_html):
    md = to_markdown(build_digest(_results(fixture_html), now=NOW))
    assert md.startswith("# Tech Pulse Digest")
    for heading in ("## Summary", "## Top Headlines", "## Hacker News", "## Lobsters", "## Slashdot"):
        assert heading in md
    assert "[Rust compiler gets 2x faster builds](https://example.com/rust-compiler)" in md
    assert "412 pts" in md and "1234 comments" in md
    assert "Could not fetch" in md  # failed source is reported, not silently dropped


def test_empty_digest():
    digest = build_digest([], now=NOW)
    assert digest["summary"]["headline"] == "No stories could be retrieved."
    assert "_No headlines available._" in to_markdown(digest)


class _FakeResp:
    def __init__(self, status, text):
        self.status_code, self.text = status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error", response=self)


class _FakeSession:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.calls = resp, exc, []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, headers, timeout))
        if self.exc:
            raise self.exc
        return self.resp


def test_fetch_source_success_sends_user_agent(fixture_html):
    session = _FakeSession(_FakeResp(200, fixture_html("hackernews.html")))
    result = fetch_source(SOURCES["hackernews"], session=session)
    assert result.ok and result.status_code == 200 and len(result.stories) == 3
    assert session.calls[0][1]["User-Agent"].startswith("tech-pulse/")


def test_fetch_source_errors_are_captured():
    r = fetch_source(SOURCES["lobsters"], session=_FakeSession(_FakeResp(503, "")))
    assert not r.ok and r.status_code == 503
    r = fetch_source(SOURCES["lobsters"], session=_FakeSession(exc=requests.ConnectionError("down")))
    assert not r.ok and r.status_code is None and "down" in r.error
    r = fetch_source(SOURCES["lobsters"], session=_FakeSession(_FakeResp(200, "<html></html>")))
    assert not r.ok and "0 stories" in r.error
