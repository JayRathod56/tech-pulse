from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Story:
    """A single headline scraped from a source."""

    source: str
    title: str
    url: str
    score: Optional[int] = None
    comments: Optional[int] = None
    discussion_url: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    rank: Optional[int] = None

    def to_dict(self) -> dict:
        return asdict(self)
