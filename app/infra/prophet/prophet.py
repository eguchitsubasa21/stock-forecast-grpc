"""
Prophet クライアント

外部ライブラリ（Prophet）との接続を担当するラッパークラス。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List

import pandas as pd
from prophet import Prophet


@dataclass(frozen=True)
class ProphetPrediction:
    """Prophet の予測結果"""

    date: date
    yhat: float
    yhat_lower: float
    yhat_upper: float


class ProphetClient:
    """Prophet モデルとの接続ラッパー"""

    def __init__(
        self,
        daily_seasonality: bool = False,
        weekly_seasonality: bool = True,
        yearly_seasonality: bool = True,
        changepoint_prior_scale: float = 0.05,
    ):
        """
        Args:
            daily_seasonality: 日次季節性
            weekly_seasonality: 週次季節性
            yearly_seasonality: 年次季節性
            changepoint_prior_scale: 変化点の柔軟性
        """
        self.daily_seasonality = daily_seasonality
        self.weekly_seasonality = weekly_seasonality
        self.yearly_seasonality = yearly_seasonality
        self.changepoint_prior_scale = changepoint_prior_scale

    def generate_dummy_historical_data(
        self,
        symbol: str,
        as_of: date,
        days: int = 365,
    ) -> pd.DataFrame:
        """
        ダミーの過去株価データを生成

        Args:
            symbol: 銘柄シンボル
            as_of: 基準日
            days: 過去データの日数

        Returns:
            Prophet用のDataFrame（ds, y列）
        """
        random.seed(hash(symbol))

        dates = []
        prices = []
        price = 100.0

        for i in range(days):
            d = as_of - timedelta(days=days - i)
            price += random.gauss(0.05, 1.5)
            price = max(price, 10.0)
            dates.append(d)
            prices.append(price)

        return pd.DataFrame({"ds": dates, "y": prices})

    def fit_and_predict(
        self,
        historical_data: pd.DataFrame,
        horizon_days: int,
    ) -> List[ProphetPrediction]:
        """
        モデルを学習し、将来を予測

        Args:
            historical_data: 過去データ（ds, y列）
            horizon_days: 予測日数

        Returns:
            ProphetPrediction のリスト
        """
        model = Prophet(
            daily_seasonality=self.daily_seasonality,
            weekly_seasonality=self.weekly_seasonality,
            yearly_seasonality=self.yearly_seasonality,
            changepoint_prior_scale=self.changepoint_prior_scale,
        )
        model.fit(historical_data)

        future = model.make_future_dataframe(periods=horizon_days)
        forecast_df = model.predict(future)

        predictions = []
        future_predictions = forecast_df.tail(horizon_days)

        for _, row in future_predictions.iterrows():
            predictions.append(ProphetPrediction(
                date=row["ds"].date(),
                yhat=row["yhat"],
                yhat_lower=row["yhat_lower"],
                yhat_upper=row["yhat_upper"],
            ))

        return predictions
