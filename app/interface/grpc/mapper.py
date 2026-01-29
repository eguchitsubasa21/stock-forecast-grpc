from __future__ import annotations
from datetime import date, datetime
from typing import Dict

from app.domain.globals.value_object import Symbol, HorizonDays
from app.domain.feature.entity import FeatureSet
from app.domain.forecast.entity import Forecast

def parse_date(s: str) -> date:
    # "YYYY-MM-DD" 想定
    return datetime.strptime(s, "%Y-%m-%d").date()

def features_to_domain(features_proto) -> FeatureSet:
    d: Dict[str, float] = {}
    for f in features_proto:
        d[f.name] = float(f.value)
    return FeatureSet(values=d)

def forecast_to_proto(pb2, forecast: Forecast):
    return pb2.PredictResponse(
        symbol=forecast.symbol.value,
        model_version=forecast.model_version.value,
        points=[
            pb2.ForecastPoint(
                date=p.date.isoformat(),
                yhat=p.yhat.value,
                yhat_lower=p.yhat_lower.value,
                yhat_upper=p.yhat_upper.value,
            )
            for p in forecast.points
        ],
        narrative=forecast.narrative or "",
    )
