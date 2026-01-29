"""
Prophet + FinBERT 予測リポジトリ実装クラス

ドメイン層の PredictorRepository を継承し、
ProphetClient と FinBERT/NewsAPI を使用して予測する。
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import List, Optional

from app.domain.globals.value_object import Symbol, HorizonDays, Yhat, ModelVersion
from app.domain.feature.entity import FeatureSet
from app.domain.forecast.repository import PredictorRepository
from app.domain.forecast.entity import Forecast, ForecastPoint
from app.domain.sentiment import SentimentAnalyzer
from app.domain.news import NewsRepository

# ProphetClient は遅延インポート（prophet ライブラリが必須のため）

logger = logging.getLogger(__name__)


class ProphetFinBERTPredictor(PredictorRepository):
    """
    Prophet + FinBERT 統合予測器

    1. ダミーの過去株価データで Prophet モデルを学習
    2. NewsRepository でニュースを取得
    3. SentimentAnalyzer でセンチメント分析
    4. センチメントスコアで予測を調整
    """

    def __init__(
        self,
        news_repository: NewsRepository,
        sentiment_analyzer: SentimentAnalyzer,
        sentiment_weight: float = 0.1,
        model_version: ModelVersion = ModelVersion("prophet-finbert-v1"),
    ):
        """
        Args:
            news_repository: ニュースリポジトリ
            sentiment_analyzer: センチメント分析器
            sentiment_weight: センチメントスコアの重み（0.0〜1.0）
            model_version: モデルバージョン
        """
        from ..prophet import ProphetClient  # 遅延インポート
        self._news_repository = news_repository
        self._sentiment_analyzer = sentiment_analyzer
        self._prophet_client = ProphetClient()
        self.sentiment_weight = sentiment_weight
        self.model_version = model_version

    def _get_sentiment_score(self, symbol: Symbol, as_of: date) -> float:
        """
        ニュースセンチメントスコアを取得

        Args:
            symbol: 銘柄シンボル
            as_of: 基準日

        Returns:
            -1.0 〜 +1.0 のスコア（ニュース取得失敗時は 0.0）
        """
        try:
            articles = self._news_repository.get_news_for_symbol(
                symbol=symbol.value,
                from_date=as_of - timedelta(days=7),
                to_date=as_of,
                max_articles=10,
            )

            if not articles:
                logger.info(f"No news found for {symbol.value}")
                return 0.0

            texts = [
                f"{a.title}. {a.description}"
                for a in articles
                if a.title or a.description
            ]

            if not texts:
                return 0.0

            score = self._sentiment_analyzer.get_average_sentiment(texts)
            logger.info(f"Sentiment score for {symbol.value}: {score:.3f} ({len(texts)} articles)")
            return score

        except Exception as e:
            logger.warning(f"Failed to get sentiment for {symbol.value}: {e}")
            return 0.0

    def predict(
        self,
        symbol: Symbol,
        as_of: date,
        horizon: HorizonDays,
        features: FeatureSet,
    ) -> Forecast:
        """
        株価予測を実行

        Args:
            symbol: 銘柄シンボル
            as_of: 基準日
            horizon: 予測期間（日数）
            features: 特徴量（現在は未使用だが将来の拡張用）

        Returns:
            Forecast: 予測結果
        """
        # 1. ダミーの過去データを生成
        historical_data = self._prophet_client.generate_dummy_historical_data(
            symbol=symbol.value,
            as_of=as_of,
        )

        # 2. Prophet で予測
        predictions = self._prophet_client.fit_and_predict(
            historical_data=historical_data,
            horizon_days=horizon.value,
        )

        # 3. センチメントスコアを取得
        sentiment_score = self._get_sentiment_score(symbol, as_of)

        # 4. 予測結果を構築（センチメントで調整）
        points: List[ForecastPoint] = []

        for pred in predictions:
            adjustment = 1.0 + (sentiment_score * self.sentiment_weight)
            yhat = pred.yhat * adjustment
            yhat_lower = pred.yhat_lower * adjustment
            yhat_upper = pred.yhat_upper * adjustment

            points.append(ForecastPoint(
                date=pred.date,
                yhat=Yhat(yhat),
                yhat_lower=Yhat(yhat_lower),
                yhat_upper=Yhat(yhat_upper),
            ))

        # ナラティブ生成
        sentiment_desc = (
            "positive" if sentiment_score > 0.1
            else "negative" if sentiment_score < -0.1
            else "neutral"
        )
        narrative = (
            f"{symbol.value} forecast using Prophet + FinBERT. "
            f"Sentiment: {sentiment_desc} ({sentiment_score:.3f}). "
            f"Adjustment weight: {self.sentiment_weight}. "
            f"Features: {features.values}"
        )

        return Forecast(
            symbol=symbol,
            model_version=self.model_version,
            points=points,
            narrative=narrative,
        )


class ProphetPredictorDummy(PredictorRepository):
    """ダミー予測器（デモ用）"""

    def __init__(self, model_version: ModelVersion = ModelVersion("prophet-dummy-v1")):
        self.model_version = model_version

    def predict(
        self,
        symbol: Symbol,
        as_of: date,
        horizon: HorizonDays,
        features: FeatureSet,
    ) -> Forecast:
        """ダミー予測（右肩上がり）"""
        points = []
        base = 100.0

        for i in range(1, horizon.value + 1):
            d = as_of + timedelta(days=i)
            y = base + i * 0.5
            points.append(ForecastPoint(
                date=d,
                yhat=Yhat(y),
                yhat_lower=Yhat(y - 2.0),
                yhat_upper=Yhat(y + 2.0),
            ))

        narrative = f"{symbol.value} is forecasted with dummy predictor. features={features.values}"
        return Forecast(
            symbol=symbol,
            model_version=self.model_version,
            points=points,
            narrative=narrative,
        )
