"""
Forecast ドメインのエンティティ

株価予測に関するエンティティを定義。
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import List

from app.domain.globals.value_object import Symbol, Yhat, ModelVersion


@dataclass(frozen=True)
class ForecastPoint:
    """予測ポイント（1日分の予測値）"""
    date: date
    yhat: Yhat        # 予測値（中央値）
    yhat_lower: Yhat  # 予測の下限（信頼区間）
    yhat_upper: Yhat  # 予測の上限（信頼区間）


@dataclass(frozen=True)
class Forecast:
    """予測結果（集約）"""
    symbol: Symbol
    model_version: ModelVersion
    points: List[ForecastPoint]
    narrative: str = ""
