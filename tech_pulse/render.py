"""Render a digest dict as JSON or Markdown."""
from __future__ import annotations

import json


def to_json(digest: dict) -> str:
    return json.dumps(digest, indent=2, ensure_ascii=False) + "\n"


def _md_escape(text: str) -> str:
    return text.replace("[", "\\[").replace("]", "\\]")


def _meta(story: dict) -> str:
    parts = []
    if story.get("score") is not None:
        parts.append(f"{story['score']} pts")
    if story.get("comments") is not None:
        c = story["comments"]
        label = f"{c} comment{'' if c == 1 else 's'}"
        parts.append(f"[{label}]({story['discussion_url']})" if story.get("discussion_url") else label)
    if story.get("tags"):
        parts.append(", ".join(f"`{t}`" for t in story["tags"]))
    return " · ".join(parts)


def _line(story: dict, with_source: bool) -> str:
    line = f"[{_md_escape(story['title'])}]({story['url']})"
    meta = _meta(story)
    if with_source:
        meta = f"{story['source']}" + (f" · {meta}" if meta else "")
    return line + (f" — {meta}" if meta else "")


def to_markdown(digest: dict) -> str:
    s = digest["summary"]
    out = [
        "# Tech Pulse Digest",
        "",
        f"_Generated {digest['generated_at']} · {s['total_stories']} stories · "
        f"{s['sources_ok']}/{s['sources_total']} sources OK_",
        "",
        "## Summary",
        "",
        s["headline"],
        "",
    ]
    if s["trending_keywords"]:
        out.append("**Trending keywords:** " + ", ".join(
            f"{k['keyword']} ({k['count']})" for k in s["trending_keywords"]))
        out.append("")

    out += ["## Top Headlines", ""]
    if digest["top_headlines"]:
        out += [f"{i}. {_line(st, True)}" for i, st in enumerate(digest["top_headlines"], 1)]
    else:
        out.append("_No headlines available._")
    out.append("")

    for src in digest["sources"]:
        out += [f"## {src['name']}", ""]
        if not src["ok"]:
            out += [f"> ⚠️ Could not fetch {src['url']}: {src['error']}", ""]
            continue
        out += [f"- {_line(st, False)}" for st in src["stories"]]
        out.append("")
    return "\n".join(out).rstrip() + "\n"
