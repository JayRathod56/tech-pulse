"""Fetching and HTML parsing for each supported news source.

Each parser takes raw HTML (str) and returns a list of :class:`Story`. Parsers
are pure functions so they can be tested offline against fixture HTML.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from . import __version__
from .models import Story

USER_AGENT = f"tech-pulse/{__version__} (+news digest script)"
DEFAULT_TIMEOUT = 15

_INT_RE = re.compile(r"\d[\d,]*")


def _first_int(text: Optional[str]) -> Optional[int]:
    if not text:
        return None
    m = _INT_RE.search(text)
    return int(m.group().replace(",", "")) if m else None


def _clean(text: str) -> str:
    return " ".join(text.split())


def fetch(url: str, session: Optional[requests.Session] = None,
          timeout: float = DEFAULT_TIMEOUT) -> requests.Response:
    """GET a URL with a polite User-Agent. Raises on non-2xx responses."""
    http = session or requests
    resp = http.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    return resp


# --------------------------------------------------------------------------
# Hacker News
# --------------------------------------------------------------------------
HN_URL = "https://news.ycombinator.com/"


def parse_hackernews(html: str, base_url: str = HN_URL) -> list[Story]:
    soup = BeautifulSoup(html, "html.parser")
    stories: list[Story] = []
    for row in soup.select("tr.athing"):
        link = row.select_one("span.titleline > a")
        if link is None:
            continue
        item_id = row.get("id")
        rank = _first_int(row.select_one("span.rank").get_text()) if row.select_one("span.rank") else None
        score = comments = None
        discussion = urljoin(base_url, f"item?id={item_id}") if item_id else None
        subtext_row = row.find_next_sibling("tr")
        if subtext_row is not None:
            score_el = subtext_row.select_one("span.score")
            score = _first_int(score_el.get_text()) if score_el else None
            for a in subtext_row.select("a"):
                txt = a.get_text().replace("\xa0", " ")
                if "comment" in txt:
                    comments = _first_int(txt)
                elif txt.strip() == "discuss":
                    comments = 0
        stories.append(Story(
            source="Hacker News",
            title=_clean(link.get_text()),
            url=urljoin(base_url, link.get("href", "")),
            score=score,
            comments=comments,
            discussion_url=discussion,
            rank=rank if rank is not None else len(stories) + 1,
        ))
    return stories


# --------------------------------------------------------------------------
# Lobsters
# --------------------------------------------------------------------------
LOBSTERS_URL = "https://lobste.rs/"


def parse_lobsters(html: str, base_url: str = LOBSTERS_URL) -> list[Story]:
    soup = BeautifulSoup(html, "html.parser")
    stories: list[Story] = []
    for li in soup.select("li.story"):
        link = li.select_one("a.u-url")
        if link is None:
            continue
        score_el = li.select_one(".voters .upvoter") or li.select_one(".voters .score")
        comments_a = li.select_one(".comments_label a")
        comments = None
        if comments_a is not None:
            txt = comments_a.get_text()
            comments = 0 if "no comments" in txt.lower() else _first_int(txt)
        stories.append(Story(
            source="Lobsters",
            title=_clean(link.get_text()),
            url=urljoin(base_url, link.get("href", "")),
            score=_first_int(score_el.get_text()) if score_el else None,
            comments=comments,
            discussion_url=urljoin(base_url, comments_a["href"]) if comments_a and comments_a.get("href") else None,
            tags=[t.get_text(strip=True) for t in li.select("ul.tags a.tag")],
            rank=len(stories) + 1,
        ))
    return stories


# --------------------------------------------------------------------------
# Slashdot
# --------------------------------------------------------------------------
SLASHDOT_URL = "https://slashdot.org/"


def parse_slashdot(html: str, base_url: str = SLASHDOT_URL) -> list[Story]:
    soup = BeautifulSoup(html, "html.parser")
    stories: list[Story] = []
    for title_span in soup.select("span.story-title"):
        link = title_span.find("a", class_=lambda c: c != "story-sourcelnk")
        if link is None or not link.get("href"):
            continue
        discussion = urljoin("https:", link["href"]) if link["href"].startswith("//") else urljoin(base_url, link["href"])
        source_link = title_span.select_one("a.story-sourcelnk")
        bubble = title_span.find_parent().select_one(".comment-bubble a") if title_span.find_parent() else None
        stories.append(Story(
            source="Slashdot",
            title=_clean(link.get_text()),
            url=source_link["href"] if source_link and source_link.get("href") else discussion,
            score=None,  # Slashdot does not expose a vote score on the front page
            comments=_first_int(bubble.get_text()) if bubble else None,
            discussion_url=discussion,
            rank=len(stories) + 1,
        ))
    return stories


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Source:
    key: str
    name: str
    url: str
    parser: Callable[[str], list[Story]]


SOURCES: dict[str, Source] = {
    "hackernews": Source("hackernews", "Hacker News", HN_URL, parse_hackernews),
    "lobsters": Source("lobsters", "Lobsters", LOBSTERS_URL, parse_lobsters),
    "slashdot": Source("slashdot", "Slashdot", SLASHDOT_URL, parse_slashdot),
}


@dataclass
class FetchResult:
    source: Source
    status_code: Optional[int]
    stories: list[Story]
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None


def fetch_source(source: Source, session: Optional[requests.Session] = None,
                 timeout: float = DEFAULT_TIMEOUT) -> FetchResult:
    """Fetch and parse one source. Never raises; errors are captured."""
    try:
        resp = fetch(source.url, session=session, timeout=timeout)
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else None
        return FetchResult(source, code, [], f"HTTP error: {exc}")
    except requests.RequestException as exc:
        return FetchResult(source, None, [], f"Request failed: {exc}")
    try:
        stories = source.parser(resp.text)
    except Exception as exc:  # defensive: markup changes shouldn't kill the digest
        return FetchResult(source, resp.status_code, [], f"Parse failed: {exc}")
    if not stories:
        return FetchResult(source, resp.status_code, [], "Parsed 0 stories (page layout may have changed)")
    return FetchResult(source, resp.status_code, stories)
