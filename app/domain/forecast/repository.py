"""
Forecast リポジトリ抽象クラス

ドメイン層でインターフェースを定義し、インフラ層で実装する。
依存性逆転の原則（DIP）により、ドメイン層は外部技術に依存しない。
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import date

from app.domain.globals.value_object import Symbol, HorizonDays
from app.domain.feature.entity import FeatureSet
from app.domain.forecast.entity import Forecast


class PredictorRepository(ABC):
    """予測器リポジトリの抽象クラス"""

    @abstractmethod
    def predict(
        self, symbol: Symbol, as_of: date, horizon: HorizonDays, features: FeatureSet
    ) -> Forecast:
        """
        株価予測を実行

        Args:
            symbol: 銘柄シンボル
            as_of: 基準日
            horizon: 予測期間
            features: 特徴量

        Returns:
            Forecast: 予測結果
        """
        ...
