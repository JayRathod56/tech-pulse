"""Acceptance test 2: the summary logic parses retrieved HTML."""
from tech_pulse.sources import parse_hackernews, parse_lobsters, parse_slashdot


def test_parse_hackernews(fixture_html):
    stories = parse_hackernews(fixture_html("hackernews.html"))
    assert [s.title for s in stories] == [
        "Rust compiler gets 2x faster builds",
        "Ask HN: How do you learn Rust?",
        "Example (YC S24) is hiring engineers",
    ]
    first, ask, job = stories
    assert first.url == "https://example.com/rust-compiler"
    assert (first.score, first.comments, first.rank) == (412, 1234, 1)
    assert first.discussion_url == "https://news.ycombinator.com/item?id=1001"
    # relative links are resolved, "discuss" means zero comments
    assert ask.url == "https://news.ycombinator.com/item?id=1002"
    assert (ask.score, ask.comments) == (15, 0)
    # job posts have no score/comments
    assert (job.score, job.comments) == (None, None)
    assert all(s.source == "Hacker News" for s in stories)


def test_parse_lobsters(fixture_html):
    stories = parse_lobsters(fixture_html("lobsters.html"))
    assert len(stories) == 2
    s = stories[0]
    assert s.title == "Rust memory safety in practice"  # whitespace normalised
    assert s.url == "https://blog.example.net/rust-memory"
    assert (s.score, s.comments) == (68, 18)
    assert s.tags == ["rust", "security"]
    assert s.discussion_url == "https://lobste.rs/s/abc123/rust_memory_safety_in_practice"
    text_post = stories[1]
    assert text_post.url == "https://lobste.rs/s/def456/what_are_you_working_on"
    assert text_post.comments == 0


def test_parse_slashdot(fixture_html):
    stories = parse_slashdot(fixture_html("slashdot.html"))
    assert [s.title for s in stories] == ["Chipmaker Announces Faster AI Chip", "Open Source Project Turns 25"]
    first, second = stories
    assert first.url == "https://www.example.com/news/ai-chip"  # external source link preferred
    assert first.discussion_url.startswith("https://tech.slashdot.org/story/")
    assert first.comments == 87
    # no external link -> falls back to the slashdot story page
    assert second.url == second.discussion_url
    assert second.comments == 3


def test_parsers_handle_empty_or_garbage_html():
    for parser in (parse_hackernews, parse_lobsters, parse_slashdot):
        assert parser("") == []
        assert parser("<html><body><p>nothing here</p></body></html>") == []
