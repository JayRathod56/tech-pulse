"""Turn scraped stories into a digest: top headlines, trending keywords, per-source lists.

The "summary" is extractive and deterministic (no LLM / API keys needed):

* **Top headlines** – stories are ranked by an engagement score normalised
  *within each source* (so a 2,000-point HN post doesn't drown out every
  Lobsters story), with front-page position as a tiebreaker / fallback.
* **Trending keywords** – the most frequent meaningful words across all titles.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Iterable, Optional

from .models import Story

STOPWORDS = frozenset("""
a about after all also an and any are as at be been but by can could did do does
for from get got has have how i if in into is it its just like make makes more
most my new no not now of off on one only or our out over own show so some than
that the their them then there these they this to too up us use using via vs
was we were what when where which who why will with without you your yours ask
hn tell launch pdf video year years s t don isn can't don't it's i'm how-to
""".split())

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-']*[A-Za-z0-9+#]|[A-Za-z]")


def tokenize(title: str) -> list[str]:
    """Lower-cased content words of a title, stopwords and 1-char tokens removed."""
    words = [w.lower().strip(".'-") for w in _WORD_RE.findall(title)]
    return [w for w in words if len(w) > 1 and w not in STOPWORDS and not w.isdigit()]


def trending_keywords(stories: Iterable[Story], top: int = 10, min_count: int = 2) -> list[dict]:
    counts: Counter[str] = Counter()
    for s in stories:
        counts.update(set(tokenize(s.title)))  # count each word once per title
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))  # deterministic ties
    return [{"keyword": w, "count": c} for w, c in ordered if c >= min_count][:top]


def _engagement(s: Story) -> float:
    return float((s.score or 0) + 2 * (s.comments or 0))


def rank_stories(stories: list[Story]) -> list[tuple[float, Story]]:
    """Return (heat, story) pairs sorted hottest first. Heat is in [0, 1]."""
    by_source: dict[str, list[Story]] = defaultdict(list)
    for s in stories:
        by_source[s.source].append(s)

    scored: list[tuple[float, Story]] = []
    for group in by_source.values():
        max_eng = max((_engagement(s) for s in group), default=0.0)
        n = len(group)
        for i, s in enumerate(group):
            position = 1.0 - (((s.rank or i + 1) - 1) / max(n, 1))
            if max_eng > 0:
                heat = 0.8 * (_engagement(s) / max_eng) + 0.2 * position
            else:
                heat = position
            scored.append((round(heat, 4), s))
    scored.sort(key=lambda p: (-p[0], p[1].source, p[1].rank or 0))
    return scored


def build_digest(results, top_n: int = 10, per_source: int = 10,
                 now: Optional[datetime] = None) -> dict:
    """Build the digest dict from a list of FetchResult objects."""
    now = now or datetime.now(timezone.utc)
    all_stories = [s for r in results for s in r.stories]
    ranked = rank_stories(all_stories)

    top = []
    for heat, s in ranked[:top_n]:
        d = s.to_dict()
        d["heat"] = heat
        top.append(d)

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "summary": {
            "total_stories": len(all_stories),
            "sources_ok": sum(1 for r in results if r.ok),
            "sources_total": len(results),
            "trending_keywords": trending_keywords(all_stories),
            "headline": _headline_sentence(ranked, all_stories),
        },
        "top_headlines": top,
        "sources": [
            {
                "key": r.source.key,
                "name": r.source.name,
                "url": r.source.url,
                "status_code": r.status_code,
                "ok": r.ok,
                "error": r.error,
                "story_count": len(r.stories),
                "stories": [s.to_dict() for s in r.stories[:per_source]],
            }
            for r in results
        ],
    }


def _headline_sentence(ranked: list[tuple[float, Story]], stories: list[Story]) -> str:
    if not ranked:
        return "No stories could be retrieved."
    sources = sorted({s.source for s in stories})
    top_story = ranked[0][1]
    kws = [k["keyword"] for k in trending_keywords(stories, top=3)]
    sentence = (f"{len(stories)} stories from {', '.join(sources)}. "
                f"Hottest: \"{top_story.title}\" ({top_story.source}).")
    if kws:
        sentence += f" Trending: {', '.join(kws)}."
    return sentence
