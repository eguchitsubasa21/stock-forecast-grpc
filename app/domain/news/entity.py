"""
ニュースエンティティ
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NewsArticle:
    """ニュース記事"""

    title: str
    description: str
    source: str
    published_at: str
    url: str
