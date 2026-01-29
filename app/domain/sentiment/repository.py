"""
センチメント分析リポジトリ（抽象クラス）
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from .entity import SentimentResult


class SentimentAnalyzer(ABC):
    """センチメント分析の抽象クラス"""

    @abstractmethod
    def analyze(self, text: str) -> SentimentResult:
        """
        単一テキストのセンチメント分析

        Args:
            text: 分析対象のテキスト

        Returns:
            SentimentResult: 分析結果
        """
        pass

    @abstractmethod
    def analyze_batch(self, texts: List[str]) -> List[SentimentResult]:
        """
        複数テキストのセンチメント分析

        Args:
            texts: 分析対象のテキストリスト

        Returns:
            SentimentResult のリスト
        """
        pass

    @abstractmethod
    def get_average_sentiment(self, texts: List[str]) -> float:
        """
        複数テキストの平均センチメントスコアを取得

        Args:
            texts: 分析対象のテキストリスト

        Returns:
            -1.0 〜 +1.0 の平均スコア
        """
        pass
