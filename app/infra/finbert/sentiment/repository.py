"""
FinBERT センチメント分析実装クラス

ドメイン層の SentimentAnalyzer を継承し、
FinBERTModelLoader を使用して外部リソースと接続する。
"""
from __future__ import annotations

from typing import List

from app.domain.sentiment import SentimentResult
from app.domain.sentiment.repository import SentimentAnalyzer

from ..model_loader import FinBERTModelLoader


class FinBERTSentimentAnalyzer(SentimentAnalyzer):
    """FinBERT を使用したセンチメント分析の実装クラス"""

    def __init__(self):
        """FinBERTModelLoader を初期化"""
        self._model_loader = FinBERTModelLoader()

    def analyze(self, text: str) -> SentimentResult:
        """
        単一テキストのセンチメント分析

        Args:
            text: 分析対象のテキスト

        Returns:
            SentimentResult: 分析結果
        """
        prediction = self._model_loader.predict(text)

        return SentimentResult(
            text=text[:100] + "..." if len(text) > 100 else text,
            label=prediction["label"],
            positive_score=prediction["positive_score"],
            negative_score=prediction["negative_score"],
            neutral_score=prediction["neutral_score"],
        )

    def analyze_batch(self, texts: List[str]) -> List[SentimentResult]:
        """
        複数テキストのセンチメント分析

        Args:
            texts: 分析対象のテキストリスト

        Returns:
            SentimentResult のリスト
        """
        return [self.analyze(text) for text in texts]

    def get_average_sentiment(self, texts: List[str]) -> float:
        """
        複数テキストの平均センチメントスコアを取得

        Args:
            texts: 分析対象のテキストリスト

        Returns:
            -1.0 〜 +1.0 の平均スコア
        """
        if not texts:
            return 0.0

        results = self.analyze_batch(texts)
        total_score = sum(r.sentiment_score for r in results)
        return total_score / len(results)
