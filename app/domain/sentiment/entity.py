"""
センチメント分析エンティティ
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SentimentResult:
    """センチメント分析結果"""

    text: str
    label: str  # "positive", "negative", "neutral"
    positive_score: float
    negative_score: float
    neutral_score: float

    @property
    def sentiment_score(self) -> float:
        """
        -1.0（非常にネガティブ）〜 +1.0（非常にポジティブ）のスコアを返す
        """
        return self.positive_score - self.negative_score
