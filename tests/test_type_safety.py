"""
gRPC vs REST 型安全性比較テスト

gRPC (Protocol Buffers):
    - .proto ファイルで型を厳密に定義
    - コンパイル時に型チェック
    - 不正な型はエラーになる

REST (JSON):
    - 型の定義がない
    - 任意の値を送受信可能
    - 型の不整合は実行時まで検出されない

Usage:
    pytest tests/test_type_safety.py -v -s
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

# gRPC関連のインポート
try:
    import grpc
    from google.protobuf.message import DecodeError
    from app.interface.grpc import forecast_pb2 as pb2
    from app.interface.grpc import forecast_pb2_grpc as pb2_grpc
    GRPC_AVAILABLE = True
except ImportError:
    GRPC_AVAILABLE = False


class TestGrpcTypeSafety:
    """gRPC の型安全性テスト"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_enforces_types(self):
        """Protocol Buffers は型を強制する"""
        # 正しい型でメッセージを作成
        price_point = pb2.PricePoint(
            ts_unix_ms=1704067200000,  # int64
            close=150.25,              # double
            volume=1000000.0,          # double
        )

        assert price_point.ts_unix_ms == 1704067200000
        assert price_point.close == 150.25
        assert price_point.volume == 1000000.0

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_type_coercion(self):
        """Protocol Buffers は型を自動変換する（安全な範囲で）"""
        # int を double フィールドに代入 → 自動変換
        price_point = pb2.PricePoint(
            ts_unix_ms=1704067200000,
            close=150,      # int → double に自動変換
            volume=1000000, # int → double に自動変換
        )

        assert isinstance(price_point.close, float)
        assert isinstance(price_point.volume, float)

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_rejects_invalid_string_to_number(self):
        """Protocol Buffers は文字列を数値フィールドに代入できない"""
        with pytest.raises(TypeError):
            pb2.PricePoint(
                ts_unix_ms="not_a_number",  # 文字列は int64 に代入不可
                close=150.25,
                volume=1000000.0,
            )

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_serialization_preserves_types(self):
        """Protocol Buffers はシリアライズ後も型を保持"""
        original = pb2.PricePoint(
            ts_unix_ms=1704067200000,
            close=150.25,
            volume=1000000.0,
        )

        # シリアライズ → デシリアライズ
        serialized = original.SerializeToString()
        restored = pb2.PricePoint()
        restored.ParseFromString(serialized)

        # 型が保持されている
        assert isinstance(restored.ts_unix_ms, int)
        assert isinstance(restored.close, float)
        assert isinstance(restored.volume, float)
        assert restored.ts_unix_ms == 1704067200000
        assert restored.close == 150.25

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_invalid_binary_raises_error(self):
        """Protocol Buffers は不正なバイナリをデコードできない"""
        invalid_binary = b"this is not a valid protobuf message"
        price_point = pb2.PricePoint()

        with pytest.raises(DecodeError):
            price_point.ParseFromString(invalid_binary)

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_request_type_safety(self):
        """リクエストメッセージの型安全性"""
        # 正しい型
        request = pb2.PriceStreamRequest(
            symbol="NVDA",
            start="2026-01-01",
            end="2026-01-31",
            chunk_size=1000,
        )

        assert request.symbol == "NVDA"
        assert request.chunk_size == 1000

        # chunk_size に文字列を代入しようとするとエラー
        with pytest.raises(TypeError):
            pb2.PriceStreamRequest(
                symbol="NVDA",
                start="2026-01-01",
                end="2026-01-31",
                chunk_size="thousand",  # 文字列は int32 に代入不可
            )

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_proto_nested_message_type_safety(self):
        """ネストされたメッセージの型安全性"""
        # Feature メッセージ
        feature = pb2.Feature(
            name="sentiment_score",
            value=0.85,
        )

        # PredictRequest に Feature を含める
        request = pb2.PredictRequest(
            symbol="NVDA",
            as_of_date="2026-01-15",
            horizon_days=30,
            features=[feature],
        )

        assert len(request.features) == 1
        assert request.features[0].name == "sentiment_score"
        assert request.features[0].value == 0.85


class TestRestTypeSafety:
    """REST (JSON) の型安全性（欠如）テスト"""

    def test_json_accepts_any_type(self):
        """JSON は任意の型を受け入れる"""
        # 正しい型
        correct_data = {
            "ts_unix_ms": 1704067200000,
            "close": 150.25,
            "volume": 1000000.0,
        }

        # 間違った型（文字列）
        wrong_type_data = {
            "ts_unix_ms": "not_a_number",  # 本来は int64
            "close": "one hundred fifty",   # 本来は double
            "volume": "a million",          # 本来は double
        }

        # どちらもJSONとして有効
        json.dumps(correct_data)  # OK
        json.dumps(wrong_type_data)  # OK（型チェックなし）

    def test_json_type_not_preserved(self):
        """JSON はシリアライズ時に型情報を失う場合がある"""
        data = {
            "integer": 1704067200000,
            "float": 150.25,
        }

        # JSON文字列に変換 → パース
        json_str = json.dumps(data)
        restored = json.loads(json_str)

        # Python では int/float は区別されるが、
        # 他の言語やシステムでは区別されない場合がある
        assert restored["integer"] == 1704067200000

    def test_json_no_schema_validation(self):
        """JSON にはスキーマ検証がない"""
        # 必須フィールドが欠けていても有効
        partial_data = {"ts_unix_ms": 1704067200000}
        json.dumps(partial_data)  # OK

        # 余分なフィールドがあっても有効
        extra_data = {
            "ts_unix_ms": 1704067200000,
            "close": 150.25,
            "volume": 1000000.0,
            "unknown_field": "unexpected",  # 未定義のフィールド
        }
        json.dumps(extra_data)  # OK

    def test_json_null_handling(self):
        """JSON の null 処理"""
        data_with_null = {
            "ts_unix_ms": None,  # null
            "close": 150.25,
            "volume": None,
        }

        # JSON として有効
        json_str = json.dumps(data_with_null)
        restored = json.loads(json_str)

        assert restored["ts_unix_ms"] is None
        assert restored["volume"] is None


class TestTypeComparisonSummary:
    """gRPC vs REST 型安全性の比較サマリー"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_comparison_summary(self, capsys):
        """型安全性の比較を表示"""
        print("\n")
        print("=" * 70)
        print("gRPC vs REST 型安全性比較")
        print("=" * 70)

        comparison = [
            ("型定義", ".proto で厳密に定義", "なし（任意のJSON）"),
            ("コンパイル時チェック", "あり（pb2生成時）", "なし"),
            ("不正な型の代入", "TypeError で即座に検出", "検出されない"),
            ("シリアライズ後の型", "バイナリで型情報を保持", "テキストで型が曖昧"),
            ("スキーマ検証", "自動", "手動実装が必要"),
            ("null/未定義", "デフォルト値", "null または未定義"),
            ("ネスト構造", "型安全", "型チェックなし"),
        ]

        print(f"\n{'項目':<20} {'gRPC':<25} {'REST (JSON)':<25}")
        print("-" * 70)

        for item, grpc_val, rest_val in comparison:
            print(f"{item:<20} {grpc_val:<25} {rest_val:<25}")

        print("\n" + "=" * 70)

        # 実際の型チェック例
        print("\n[実例] 不正な型を代入した場合:")
        print("-" * 40)

        print("\ngRPC (Protocol Buffers):")
        print('  pb2.PricePoint(ts_unix_ms="invalid")')
        print("  → TypeError 発生")

        print("\nREST (JSON):")
        print('  json.dumps({"ts_unix_ms": "invalid"})')
        print("  → エラーなし（不正な型でも受け入れる）")

        print("\n" + "=" * 70)

        captured = capsys.readouterr()
        assert "gRPC vs REST 型安全性比較" in captured.out


@dataclass
class TypeSafetyResult:
    """型安全性テスト結果"""
    test_name: str
    grpc_safe: bool
    rest_safe: bool
    description: str


class TestTypeSafetyMatrix:
    """型安全性マトリックステスト"""

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_string_to_number_field(self):
        """文字列を数値フィールドに代入"""
        # gRPC: TypeError で拒否
        grpc_rejects = False
        try:
            pb2.PricePoint(ts_unix_ms="invalid")
        except TypeError:
            grpc_rejects = True

        assert grpc_rejects, "gRPC should reject string in numeric field"

        # REST: 受け入れる（型安全ではない）
        json_str = json.dumps({"ts_unix_ms": "invalid"})
        assert json_str is not None, "JSON accepts any type"

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_invalid_binary_decoding(self):
        """不正なバイナリのデコード"""
        # gRPC: DecodeError
        grpc_rejects = False
        try:
            p = pb2.PricePoint()
            p.ParseFromString(b"invalid binary data here")
        except DecodeError:
            grpc_rejects = True

        assert grpc_rejects, "gRPC should reject invalid binary"

        # REST: JSONDecodeError
        rest_rejects = False
        try:
            json.loads("invalid json")
        except json.JSONDecodeError:
            rest_rejects = True

        assert rest_rejects, "JSON should reject invalid format"

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_missing_fields(self):
        """必須フィールドの欠落"""
        # gRPC: デフォルト値が設定される
        empty_point = pb2.PricePoint()
        assert empty_point.ts_unix_ms == 0  # デフォルト値
        assert empty_point.close == 0.0     # デフォルト値
        assert empty_point.volume == 0.0    # デフォルト値

        # REST: フィールドが存在しない
        partial_json = json.loads('{"ts_unix_ms": 123}')
        assert "close" not in partial_json
        assert "volume" not in partial_json

    @pytest.mark.skipif(not GRPC_AVAILABLE, reason="gRPC modules not available")
    def test_extra_fields(self):
        """未定義フィールドの追加"""
        # gRPC: 未定義フィールドは無視される
        point = pb2.PricePoint(
            ts_unix_ms=123,
            close=100.0,
            volume=1000.0,
        )
        # 未定義フィールドを設定しようとしてもエラーにならない
        # （ただし無視される）

        # REST: 何でも追加可能
        json_with_extra = {
            "ts_unix_ms": 123,
            "close": 100.0,
            "volume": 1000.0,
            "extra_field": "anything",
            "another_field": [1, 2, 3],
        }
        json.dumps(json_with_extra)  # OK
