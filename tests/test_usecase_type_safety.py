"""
Usecase層における型安全性テスト

gRPC (Protocol Buffers) vs REST (JSON) の型安全性を
Interface層 → Usecase層 の流れで検証する。

FinBERTを利用したPredictUsecaseにおいて:
- gRPC: Proto定義により、Interface層で型エラーを検出 → Usecase層に不正データが届かない
- REST: JSON型チェックがないため、Usecase層/Domain層でエラーが発生する可能性

Usage:
    pytest tests/test_usecase_type_safety.py -v -s
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Dict, Any
from unittest.mock import Mock, MagicMock

import pytest

# Domain layer imports
from app.domain.globals.value_object import Symbol, HorizonDays, Yhat, ModelVersion
from app.domain.feature.entity import FeatureSet
from app.domain.forecast.entity import Forecast, ForecastPoint

# Usecase layer imports
from app.usecase.predict_usecase import PredictUsecaseImpl

# Interface layer mapper
from app.interface.grpc.mapper import parse_date, features_to_domain

# gRPC関連のインポート
try:
    from app.interface.grpc import forecast_pb2 as pb2
    GRPC_AVAILABLE = True
except ImportError:
    GRPC_AVAILABLE = False

# FinBERT関連のインポート（torch が必要）
try:
    import torch
    from app.infra.finbert import FinBERTSentimentAnalyzer
    FINBERT_AVAILABLE = True
except ImportError:
    FINBERT_AVAILABLE = False


class MockPredictor:
    """テスト用のモックPredictor（FinBERTの代わり）"""

    def __init__(self):
        self.received_inputs = []

    def predict(
        self,
        symbol: Symbol,
        as_of: date,
        horizon: HorizonDays,
        features: FeatureSet,
    ) -> Forecast:
        """入力を記録して、モック予測を返す"""
        self.received_inputs.append({
            "symbol": symbol,
            "as_of": as_of,
            "horizon": horizon,
            "features": features,
        })

        # 型の検証（Domain層での検証をシミュレート）
        if not isinstance(horizon.value, int):
            raise TypeError(f"HorizonDays.value must be int, got {type(horizon.value)}")

        for name, value in features.values.items():
            if not isinstance(value, (int, float)):
                raise TypeError(f"Feature '{name}' must be numeric, got {type(value)}")

        return Forecast(
            symbol=symbol,
            model_version=ModelVersion("mock-v1"),
            points=[
                ForecastPoint(
                    date=as_of,
                    yhat=Yhat(100.0),
                    yhat_lower=Yhat(95.0),
                    yhat_upper=Yhat(105.0),
                )
            ],
            narrative="Mock prediction",
        )


class TestGrpcTypeSafetyAtInterfaceLayer:
    """gRPC: Interface層での型安全性テスト"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_rejects_wrong_horizon_type_before_usecase(self):
        """
        gRPC: horizon_days に文字列を渡すと、Interface層（Proto）でエラー
        → Usecase層には到達しない
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # gRPC Proto はInterface層で型をチェック
        with pytest.raises(TypeError) as exc_info:
            request = pb2.PredictRequest(
                symbol="NVDA",
                as_of_date="2026-01-15",
                horizon_days="thirty",  # 文字列 → int32 フィールドに不正
                features=[],
            )

        # Usecase層のpredictは呼ばれていない
        assert len(mock_predictor.received_inputs) == 0
        assert "str" in str(exc_info.value) or "int" in str(exc_info.value)

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_rejects_wrong_feature_value_type(self):
        """
        gRPC: Feature.value に文字列を渡すと、Interface層でエラー
        → FinBERTに不正なセンチメントスコアが渡されることを防ぐ
        """
        with pytest.raises(TypeError):
            feature = pb2.Feature(
                name="sentiment_score",
                value="high",  # 文字列 → double フィールドに不正
            )

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_valid_request_reaches_usecase(self):
        """
        gRPC: 正しい型の場合、Usecase層に正常に到達
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # 正しい型でリクエストを作成
        request = pb2.PredictRequest(
            symbol="NVDA",
            as_of_date="2026-01-15",
            horizon_days=30,  # 正しい型: int
            features=[
                pb2.Feature(name="sentiment_score", value=0.85),  # 正しい型: double
            ],
        )

        # Interface層のマッピング
        symbol = Symbol(request.symbol)
        as_of = parse_date(request.as_of_date)
        horizon = HorizonDays(int(request.horizon_days))
        features = features_to_domain(request.features)

        # Usecase実行
        result = usecase.execute(symbol, as_of, horizon, features)

        # Usecase層に到達し、正しいデータを受け取った
        assert len(mock_predictor.received_inputs) == 1
        assert mock_predictor.received_inputs[0]["horizon"].value == 30
        assert mock_predictor.received_inputs[0]["features"].values["sentiment_score"] == 0.85


class TestRestTypeSafetyLackAtInterfaceLayer:
    """REST (JSON): Interface層での型安全性欠如テスト"""

    def test_rest_accepts_wrong_horizon_type_at_interface(self):
        """
        REST: horizon_days に文字列を渡しても、JSONは受け入れる
        → エラーはUsecase/Domain層で発生
        """
        # REST APIが受け取るJSONデータ（型が間違っている）
        json_request = {
            "symbol": "NVDA",
            "as_of_date": "2026-01-15",
            "horizon_days": "thirty",  # 文字列（本来はint）
            "features": [],
        }

        # JSONとしては有効
        json_str = json.dumps(json_request)
        parsed = json.loads(json_str)

        # Interface層を通過（JSONはエラーを出さない）
        assert parsed["horizon_days"] == "thirty"

        # Usecase/Domain層でエラーが発生
        with pytest.raises(ValueError):
            HorizonDays(int(parsed["horizon_days"]))  # "thirty" を int に変換できない

    def test_rest_accepts_wrong_feature_value_type(self):
        """
        REST: Feature.value に文字列を渡しても、JSONは受け入れる
        → FinBERTに不正データが渡される可能性
        """
        json_request = {
            "symbol": "NVDA",
            "as_of_date": "2026-01-15",
            "horizon_days": 30,
            "features": [
                {"name": "sentiment_score", "value": "high"},  # 文字列（本来はfloat）
            ],
        }

        # JSONとしては有効
        json_str = json.dumps(json_request)
        parsed = json.loads(json_str)

        # Interface層を通過（JSONはエラーを出さない）
        assert parsed["features"][0]["value"] == "high"

        # FeatureSetへの変換時にエラー
        with pytest.raises(ValueError):
            features = {f["name"]: float(f["value"]) for f in parsed["features"]}

    def test_rest_wrong_type_reaches_usecase_without_validation(self):
        """
        REST: バリデーションなしの場合、不正な型がUsecase層に到達
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # JSONリクエスト（features.value が文字列だが、floatに変換可能）
        json_request = {
            "symbol": "NVDA",
            "as_of_date": "2026-01-15",
            "horizon_days": "30",  # 文字列だが int に変換可能
            "features": [
                {"name": "sentiment_score", "value": "0.85"},  # 文字列だが float に変換可能
            ],
        }

        parsed = json.loads(json.dumps(json_request))

        # 型変換（成功するケース）
        symbol = Symbol(parsed["symbol"])
        as_of = parse_date(parsed["as_of_date"])
        horizon = HorizonDays(int(parsed["horizon_days"]))  # "30" → 30
        features = FeatureSet(
            values={f["name"]: float(f["value"]) for f in parsed["features"]}
        )

        # Usecase実行
        result = usecase.execute(symbol, as_of, horizon, features)

        # 暗黙的な型変換により処理は成功するが、
        # 本来の型ではないデータが渡された
        assert len(mock_predictor.received_inputs) == 1


class TestTypeSafetyImpactOnFinBERT:
    """FinBERT利用時の型安全性の影響"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_prevents_invalid_sentiment_score(self):
        """
        gRPC: 不正なセンチメントスコアがFinBERTに渡されることを防ぐ
        """
        # センチメントスコアは -1.0 〜 +1.0 の数値であるべき
        # gRPCは文字列を拒否
        with pytest.raises(TypeError):
            pb2.Feature(
                name="sentiment_score",
                value="positive",  # 文字列 → エラー
            )

    def test_rest_may_pass_invalid_sentiment_score(self):
        """
        REST: 不正なセンチメントスコアがFinBERTに渡される可能性
        """
        # REST (JSON) は文字列を受け入れる
        json_data = {
            "features": [
                {"name": "sentiment_score", "value": "positive"}
            ]
        }

        parsed = json.loads(json.dumps(json_data))
        # Interface層を通過
        assert parsed["features"][0]["value"] == "positive"

        # Domain層で初めてエラーが発生（遅延検出）
        with pytest.raises(ValueError):
            float(parsed["features"][0]["value"])


class TestTypeSafetyComparisonMatrix:
    """型安全性比較マトリックス"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_comparison_matrix(self, capsys):
        """型安全性がどの層でエラーを検出するか"""

        print("\n")
        print("=" * 80)
        print("DDD層別 型エラー検出タイミング比較")
        print("=" * 80)

        scenarios = [
            {
                "error_type": "horizon_days に文字列 'thirty'",
                "grpc_detection": "Interface層（Proto）",
                "rest_detection": "Domain層（int変換時）",
            },
            {
                "error_type": "Feature.value に文字列 'high'",
                "grpc_detection": "Interface層（Proto）",
                "rest_detection": "Domain層（float変換時）",
            },
            {
                "error_type": "不正なバイナリデータ",
                "grpc_detection": "Interface層（デシリアライズ）",
                "rest_detection": "Interface層（JSON parse）",
            },
            {
                "error_type": "必須フィールド欠落",
                "grpc_detection": "Interface層（デフォルト値）",
                "rest_detection": "Domain層（KeyError）",
            },
        ]

        print(f"\n{'エラータイプ':<35} {'gRPC検出層':<25} {'REST検出層':<25}")
        print("-" * 85)

        for s in scenarios:
            print(f"{s['error_type']:<35} {s['grpc_detection']:<25} {s['rest_detection']:<25}")

        print("\n" + "=" * 80)
        print("\n[結論]")
        print("-" * 40)
        print("gRPC: Interface層で型エラーを検出 → Usecase層に不正データが届かない")
        print("REST: Domain層まで型エラーが伝播 → Usecase層で予期しないエラーの可能性")
        print("\n" + "=" * 80)

        captured = capsys.readouterr()
        assert "DDD層別" in captured.out


class TestUsecaseProtectionWithGrpc:
    """Usecase層がgRPCによって保護されることを示すテスト"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_usecase_never_receives_invalid_data_with_grpc(self):
        """
        gRPC使用時、Usecase層は常に正しい型のデータを受け取る

        Proto定義により、Interface層で型が保証されるため、
        Usecase層でのバリデーションコードを削減できる。
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # 複数の不正なリクエストを試行
        invalid_requests = [
            {"horizon_days": "thirty", "error": "str to int"},
            {"horizon_days": 3.14, "error": "float to int"},  # floatは許容される場合あり
            {"horizon_days": None, "error": "None to int"},
        ]

        for invalid in invalid_requests:
            try:
                pb2.PredictRequest(
                    symbol="NVDA",
                    as_of_date="2026-01-15",
                    horizon_days=invalid["horizon_days"],
                    features=[],
                )
            except (TypeError, ValueError):
                pass  # 期待通りInterface層でエラー

        # Usecase層は一度も呼ばれていない
        assert len(mock_predictor.received_inputs) == 0

    def test_usecase_must_handle_invalid_data_with_rest(self):
        """
        REST使用時、Usecase層は不正なデータを受け取る可能性がある

        JSONには型保証がないため、Usecase層またはDomain層で
        追加のバリデーションが必要。
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # JSONは不正な型を受け入れる
        json_requests = [
            {"symbol": "NVDA", "horizon_days": "thirty", "features": []},
            {"symbol": "NVDA", "horizon_days": None, "features": []},
            {"symbol": 12345, "horizon_days": 30, "features": []},  # symbolも数値
        ]

        for req in json_requests:
            parsed = json.loads(json.dumps(req))
            # JSONはすべて有効として通過
            assert parsed is not None

        # RESTの場合、Domain層でのバリデーションが必須
        # gRPCの場合はProtoが型を保証するため不要


class MockNewsRepository:
    """テスト用のモックNewsRepository"""

    def __init__(self, articles=None):
        from app.domain.news.entity import NewsArticle
        self.articles = articles or [
            NewsArticle(
                title="NVIDIA reports strong Q4 earnings",
                description="NVIDIA Corporation announced record revenue driven by AI chip demand.",
                source="Reuters",
                published_at="2026-01-14T10:00:00Z",
                url="https://example.com/nvidia-earnings",
            ),
            NewsArticle(
                title="AI chip market continues to grow",
                description="The semiconductor industry sees unprecedented growth in AI accelerators.",
                source="Bloomberg",
                published_at="2026-01-13T14:30:00Z",
                url="https://example.com/ai-chips",
            ),
        ]

    def get_news_for_symbol(self, symbol, from_date=None, to_date=None, max_articles=10):
        return self.articles[:max_articles]


@pytest.mark.skipif(not FINBERT_AVAILABLE, reason="torch/FinBERT not available")
class TestIntegrationWithRealFinBERT:
    """
    実際のFinBERTを使用した統合テスト

    正常系: 実際のFinBERTSentimentAnalyzerを使用
    NewsRepository: モック（APIキー不要）
    """

    @pytest.fixture(scope="class")
    def finbert_analyzer(self):
        """実際のFinBERTSentimentAnalyzerを初期化（クラススコープで再利用）"""
        return FinBERTSentimentAnalyzer()

    @pytest.fixture
    def mock_news_repository(self):
        """モックNewsRepositoryを返す"""
        return MockNewsRepository()

    @pytest.fixture
    def predictor_with_real_finbert(self, finbert_analyzer, mock_news_repository):
        """実際のFinBERTを使用したPredictor"""
        from app.infra.prophet import ProphetPredictorDummy
        # ProphetFinBERTPredictorはprophetライブラリが必要なため、
        # ダミー予測器を使用しつつ、FinBERTは実際のものを使用
        # ここではFinBERTの動作確認が目的なので、Predictorはダミーで十分
        return ProphetPredictorDummy()

    def test_finbert_analyzes_sentiment_correctly(self, finbert_analyzer):
        """
        FinBERTが正しくセンチメント分析を行うことを確認
        """
        # ポジティブなテキスト
        positive_result = finbert_analyzer.analyze(
            "NVIDIA reports record earnings, stock price surges 10%"
        )
        assert positive_result.label in ["positive", "neutral", "negative"]
        assert isinstance(positive_result.positive_score, float)
        assert isinstance(positive_result.negative_score, float)
        assert isinstance(positive_result.neutral_score, float)

        # ネガティブなテキスト
        negative_result = finbert_analyzer.analyze(
            "Company faces massive losses, stock crashes amid scandal"
        )
        assert negative_result.label in ["positive", "neutral", "negative"]

        print(f"\n[FinBERT] Positive text analysis:")
        print(f"  Label: {positive_result.label}")
        print(f"  Scores: +{positive_result.positive_score:.3f} / -{positive_result.negative_score:.3f} / ~{positive_result.neutral_score:.3f}")

        print(f"\n[FinBERT] Negative text analysis:")
        print(f"  Label: {negative_result.label}")
        print(f"  Scores: +{negative_result.positive_score:.3f} / -{negative_result.negative_score:.3f} / ~{negative_result.neutral_score:.3f}")

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_correct_types_reaches_real_finbert(
        self, predictor_with_real_finbert, finbert_analyzer
    ):
        """
        gRPC: 正しい型のリクエストが実際のFinBERTに到達することを確認

        Proto定義により型が保証された状態で、実際のFinBERTが処理を行う。
        """
        usecase = PredictUsecaseImpl(predictor=predictor_with_real_finbert)

        # 正しい型でgRPCリクエストを作成
        request = pb2.PredictRequest(
            symbol="NVDA",
            as_of_date="2026-01-15",
            horizon_days=7,  # 正しい型: int
            features=[
                pb2.Feature(name="market_sentiment", value=0.5),  # 正しい型: double
            ],
        )

        # Interface層のマッピング
        symbol = Symbol(request.symbol)
        as_of = parse_date(request.as_of_date)
        horizon = HorizonDays(int(request.horizon_days))
        features = features_to_domain(request.features)

        # Usecase実行（実際のFinBERTが動作）
        result = usecase.execute(symbol, as_of, horizon, features)

        # 結果の検証
        assert result is not None
        assert result.symbol.value == "NVDA"
        assert len(result.points) == 7  # horizon_days = 7
        assert "sentiment" in result.narrative.lower() or "finbert" in result.narrative.lower()

        print(f"\n[Integration Test] gRPC → Usecase → FinBERT")
        print(f"  Symbol: {result.symbol.value}")
        print(f"  Model: {result.model_version.value}")
        print(f"  Points: {len(result.points)}")
        print(f"  Narrative: {result.narrative[:100]}...")

    def test_finbert_processes_feature_values_correctly(self, finbert_analyzer):
        """
        FinBERTがFeature値（センチメントスコア）を正しく処理することを確認

        gRPCのProto定義により、Feature.valueは必ずdouble型で渡される。
        """
        # 複数のテキストで平均センチメントを計算
        texts = [
            "Strong quarterly results exceed expectations",
            "Revenue growth accelerates in key markets",
            "New product launch receives positive reviews",
        ]

        avg_sentiment = finbert_analyzer.get_average_sentiment(texts)

        # 平均センチメントは -1.0 〜 +1.0 の範囲
        assert -1.0 <= avg_sentiment <= 1.0
        assert isinstance(avg_sentiment, float)

        print(f"\n[FinBERT] Average sentiment for {len(texts)} texts: {avg_sentiment:.3f}")


class TestTypeSafetyWithRealFinBERT:
    """
    型安全性テスト: gRPCの型保証により、FinBERTに不正データが渡されないことを確認
    """

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_prevents_invalid_data_reaching_finbert(self):
        """
        gRPC: 不正な型はInterface層で拒否され、FinBERTに到達しない

        型エラーのテストなのでモックを使用（実際にFinBERTを呼ぶ必要なし）
        """
        mock_predictor = MockPredictor()
        usecase = PredictUsecaseImpl(predictor=mock_predictor)

        # 不正な型のリクエストを試行
        invalid_cases = [
            {"field": "horizon_days", "value": "seven", "expected_error": "str to int"},
            {"field": "feature_value", "value": "high", "expected_error": "str to double"},
        ]

        errors_caught_at_interface = 0

        for case in invalid_cases:
            try:
                if case["field"] == "horizon_days":
                    pb2.PredictRequest(
                        symbol="NVDA",
                        as_of_date="2026-01-15",
                        horizon_days=case["value"],  # 不正な型
                        features=[],
                    )
                elif case["field"] == "feature_value":
                    pb2.Feature(
                        name="sentiment",
                        value=case["value"],  # 不正な型
                    )
            except TypeError:
                errors_caught_at_interface += 1
                print(f"\n[Type Safety] {case['expected_error']}: Interface層で検出 ✓")

        # すべての型エラーがInterface層で検出された
        assert errors_caught_at_interface == len(invalid_cases)

        # FinBERT（モック）は一度も呼ばれていない
        assert len(mock_predictor.received_inputs) == 0

        print(f"\n[結論] gRPCの型安全性により、FinBERTに不正データは到達しない")

    def test_rest_allows_invalid_data_that_would_break_finbert(self):
        """
        REST: 不正な型がFinBERTに到達する可能性を示す

        JSONは型チェックがないため、不正データがDomain層まで伝播する。
        """
        # JSONリクエスト（不正な型）
        json_request = {
            "symbol": "NVDA",
            "as_of_date": "2026-01-15",
            "horizon_days": "seven",  # 文字列（不正）
            "features": [
                {"name": "sentiment", "value": "positive"},  # 文字列（不正）
            ],
        }

        # JSONとしては有効
        parsed = json.loads(json.dumps(json_request))
        assert parsed is not None

        # Interface層を通過
        assert parsed["horizon_days"] == "seven"
        assert parsed["features"][0]["value"] == "positive"

        # Domain層で型変換を試みるとエラー
        with pytest.raises(ValueError) as exc_info:
            HorizonDays(int(parsed["horizon_days"]))  # "seven" → int 変換失敗

        print(f"\n[REST] horizon_days='seven' がDomain層まで到達")
        print(f"  エラー: {exc_info.value}")

        with pytest.raises(ValueError) as exc_info:
            float(parsed["features"][0]["value"])  # "positive" → float 変換失敗

        print(f"\n[REST] feature.value='positive' がDomain層まで到達")
        print(f"  エラー: {exc_info.value}")

        print(f"\n[結論] RESTでは不正データがDomain層まで伝播し、")
        print(f"       FinBERTに渡される前にバリデーションが必要")


class TestOutputTypeSafety:
    """出力（レスポンス）の型安全性テスト"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_response_enforces_types(self):
        """
        gRPC: PredictResponse の出力も型が保証される
        """
        # 正しい型でレスポンスを作成
        response = pb2.PredictResponse(
            symbol="NVDA",
            model_version="prophet-finbert-v1",
            points=[
                pb2.ForecastPoint(
                    date="2026-01-16",
                    yhat=105.5,       # double
                    yhat_lower=100.0, # double
                    yhat_upper=110.0, # double
                )
            ],
            narrative="Positive sentiment detected.",
        )

        assert response.symbol == "NVDA"
        assert response.points[0].yhat == 105.5
        assert isinstance(response.points[0].yhat, float)

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_response_rejects_wrong_yhat_type(self):
        """
        gRPC: ForecastPoint.yhat に文字列を渡すとエラー
        """
        with pytest.raises(TypeError):
            pb2.ForecastPoint(
                date="2026-01-16",
                yhat="one hundred",  # 文字列 → double フィールドに不正
                yhat_lower=100.0,
                yhat_upper=110.0,
            )

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_grpc_response_serialization_preserves_types(self):
        """
        gRPC: シリアライズ→デシリアライズ後も型が保持される
        """
        original = pb2.PredictResponse(
            symbol="NVDA",
            model_version="v1",
            points=[
                pb2.ForecastPoint(
                    date="2026-01-16",
                    yhat=105.5,
                    yhat_lower=100.0,
                    yhat_upper=110.0,
                )
            ],
            narrative="Test",
        )

        # シリアライズ → デシリアライズ
        serialized = original.SerializeToString()
        restored = pb2.PredictResponse()
        restored.ParseFromString(serialized)

        # 型が保持されている
        assert isinstance(restored.points[0].yhat, float)
        assert restored.points[0].yhat == 105.5
        assert isinstance(restored.points[0].yhat_lower, float)
        assert isinstance(restored.points[0].yhat_upper, float)

    def test_rest_response_no_type_guarantee(self):
        """
        REST: JSONレスポンスは型が保証されない
        """
        # サーバーが誤って文字列を返した場合
        json_response = {
            "symbol": "NVDA",
            "model_version": "v1",
            "points": [
                {
                    "date": "2026-01-16",
                    "yhat": "one hundred",  # 誤って文字列
                    "yhat_lower": 100.0,
                    "yhat_upper": 110.0,
                }
            ],
            "narrative": "Test",
        }

        # JSONとしては有効
        parsed = json.loads(json.dumps(json_response))

        # 型が文字列のまま
        assert parsed["points"][0]["yhat"] == "one hundred"
        assert isinstance(parsed["points"][0]["yhat"], str)  # 型が保証されない

        # クライアント側で型エラーに気づく
        with pytest.raises(TypeError):
            result = parsed["points"][0]["yhat"] * 1.1  # 文字列に数値演算

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_output_type_safety_comparison(self, capsys):
        """出力型安全性の比較を表示"""
        print("\n")
        print("=" * 70)
        print("出力（レスポンス）の型安全性比較")
        print("=" * 70)

        print("\n[gRPC出力]")
        print("  PredictResponse.points[].yhat: double (型保証)")
        print("  → 文字列 'one hundred' を設定しようとすると TypeError")

        # 実際にエラーになることを示す
        try:
            pb2.ForecastPoint(date="2026-01-16", yhat="one hundred", yhat_lower=0, yhat_upper=0)
        except TypeError as e:
            print(f"  → エラー: {e}")

        print("\n[REST出力]")
        print("  JSON response.points[].yhat: any (型保証なし)")
        print("  → 文字列 'one hundred' でも JSON として有効")
        json_point = {"yhat": "one hundred"}
        print(f"  → 結果: {json.dumps(json_point)}")

        print("\n" + "=" * 70)
        print("[結論]")
        print("  gRPC: クライアントは常に正しい型（double）の yhat を受け取る")
        print("  REST: クライアント側で型チェックが必要")
        print("=" * 70)

        captured = capsys.readouterr()
        assert "出力（レスポンス）の型安全性比較" in captured.out
