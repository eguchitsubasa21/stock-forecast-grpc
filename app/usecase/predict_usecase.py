"""
株価予測ユースケース
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from app.domain.globals.value_object import Symbol, HorizonDays
from app.domain.feature.entity import FeatureSet
from app.domain.forecast.repository import PredictorRepository
from app.domain.forecast.entity import Forecast


class PredictUsecase(ABC):
    """株価予測ユースケース（抽象クラス）"""

    @abstractmethod
    def execute(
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
            features: 特徴量

        Returns:
            Forecast: 予測結果
        """
        pass


@dataclass
class PredictUsecaseImpl(PredictUsecase):
    """株価予測ユースケース（実装クラス）"""

    predictor: PredictorRepository

    def execute(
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
            features: 特徴量

        Returns:
            Forecast: 予測結果
        """
        return self.predictor.predict(symbol, as_of, horizon, features)
