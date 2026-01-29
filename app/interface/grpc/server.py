from __future__ import annotations
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

# .env ファイルを読み込み
from dotenv import load_dotenv
load_dotenv()

from concurrent import futures
import grpc

from app.interface.grpc import forecast_pb2 as pb2
from app.interface.grpc import forecast_pb2_grpc as pb2_grpc

import os
from app.domain.globals.value_object import Symbol, HorizonDays
from app.interface.grpc.mapper import parse_date, features_to_domain, forecast_to_proto
from app.usecase.predict_usecase import PredictUsecaseImpl
from app.usecase.stream_prices_usecase import StreamPricesUsecaseImpl
from app.infra.yahoo_finance import YahooFinancePriceRepository

# 環境変数 USE_DUMMY_PREDICTOR=1 でダミー予測器を使用
USE_DUMMY_PREDICTOR = os.getenv("USE_DUMMY_PREDICTOR", "0") == "1"


def create_predictor():
    """予測器を作成"""
    if USE_DUMMY_PREDICTOR:
        from app.infra.prophet import ProphetPredictorDummy
        return ProphetPredictorDummy()
    else:
        from app.infra.prophet import ProphetFinBERTPredictor
        from app.infra.newsapi import NewsAPIRepository
        from app.infra.finbert import FinBERTSentimentAnalyzer

        return ProphetFinBERTPredictor(
            news_repository=NewsAPIRepository(),
            sentiment_analyzer=FinBERTSentimentAnalyzer(),
        )


class ForecastService(pb2_grpc.ForecastServiceServicer):
    def __init__(self):
        self.predict_uc = PredictUsecaseImpl(predictor=create_predictor())
        self.stream_uc = StreamPricesUsecaseImpl(repo=YahooFinancePriceRepository())

    def Predict(self, request, context):
        # バリデーションは本来ここで（例：horizon>0、日付形式など）
        try:
            symbol = Symbol(request.symbol)
            as_of = parse_date(request.as_of_date)
            horizon = HorizonDays(int(request.horizon_days))
            features = features_to_domain(request.features)
        except Exception as e:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f"bad request: {e}")
            return pb2.PredictResponse()

        forecast = self.predict_uc.execute(symbol, as_of, horizon, features)
        return forecast_to_proto(pb2, forecast)

    def StreamPrices(self, request, context):
        try:
            symbol = Symbol(request.symbol)
            start = parse_date(request.start)
            end = parse_date(request.end)
            chunk_size = int(request.chunk_size or 1000)
        except Exception as e:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f"bad request: {e}")
            return

        # "stream"として順次返す
        for p in self.stream_uc.execute(symbol, start, end, chunk_size):
            yield pb2.PricePoint(ts_unix_ms=p.ts_unix_ms, close=p.close, volume=p.volume)

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    pb2_grpc.add_ForecastServiceServicer_to_server(ForecastService(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    print("ForecastService listening on :50051")
    server.wait_for_termination()

if __name__ == "__main__":
    serve()
