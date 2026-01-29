# Stock Forecast gRPC Service

gRPC ベースの株価予測サービス。DDD（ドメイン駆動設計）+ クリーンアーキテクチャで構成されています。

## 構成

```
stock-forecast-grpc/
├── proto/                          # Protocol Buffers 定義
│   └── forecast.proto
│
├── app/
│   ├── domain/                     # ドメイン層（ビジネスロジック）
│   │   ├── globals/
│   │   │   └── value_object.py         # Symbol, HorizonDays, Yhat, ModelVersion
│   │   ├── feature/
│   │   │   └── entity.py               # FeatureSet
│   │   ├── forecast/
│   │   │   ├── entity.py               # ForecastPoint, Forecast
│   │   │   └── repository.py           # PredictorRepository（抽象）
│   │   ├── news/
│   │   │   ├── entity.py               # NewsArticle
│   │   │   └── repository.py           # NewsRepository（抽象）
│   │   ├── price/
│   │   │   ├── entity.py               # PricePoint
│   │   │   └── repository.py           # PriceRepository（抽象）
│   │   └── sentiment/
│   │       ├── entity.py               # SentimentResult
│   │       └── repository.py           # SentimentAnalyzer（抽象）
│   │
│   ├── usecase/                    # ユースケース層
│   │   ├── predict_usecase.py          # PredictUsecase, PredictUsecaseImpl
│   │   └── stream_prices_usecase.py    # StreamPricesUsecase, StreamPricesUsecaseImpl
│   │
│   ├── infra/                      # インフラ層（外部リソース接続）
│   │   ├── finbert/
│   │   │   ├── model_loader.py         # FinBERTModelLoader（モデルラッパー）
│   │   │   ├── models/                 # FinBERTモデルファイル（ローカル）
│   │   │   └── sentiment/
│   │   │       └── repository.py       # FinBERTSentimentAnalyzer（実装）
│   │   ├── newsapi/
│   │   │   ├── newsapi.py              # NewsAPIClient（APIラッパー）
│   │   │   └── news/
│   │   │       └── repository.py       # NewsAPIRepository（実装）
│   │   ├── prophet/
│   │   │   ├── prophet.py              # ProphetClient（モデルラッパー）
│   │   │   └── forecast/
│   │   │       └── repository.py       # ProphetFinBERTPredictor, ProphetPredictorDummy
│   │   └── yahoo_finance/
│   │       ├── yahoo_finance.py        # YahooFinanceClient（ダミー）
│   │       └── price/
│   │           └── repository.py       # YahooFinancePriceRepository（実装）
│   │
│   └── interface/                  # インターフェース層
│       ├── grpc/
│       │   ├── server.py               # gRPCサーバー
│       │   ├── mapper.py               # Proto ↔ Domain マッパー
│       │   ├── forecast_pb2.py         # 生成されたProtoコード
│       │   └── forecast_pb2_grpc.py    # 生成されたgRPCコード
│       └── rest/
│           └── server.py               # REST (NDJSON) サーバー
│
├── tests/                          # テスト
│   ├── test_benchmark.py               # gRPC vs REST 速度比較ベンチマーク
│   ├── test_type_safety.py             # 型安全性テスト（基本）
│   └── test_usecase_type_safety.py     # 型安全性テスト（DDD層別・FinBERT統合）
│
├── tools/
│   └── gen_proto.sh                # Proto生成スクリプト
│
├── requirements.txt
└── README.md
```

## DDD + クリーンアーキテクチャ

```
┌─────────────────────────────────────────────────────────────────┐
│                      Interface層                                │
│   ┌─────────────┐              ┌─────────────┐                 │
│   │    gRPC     │              │    REST     │                 │
│   │  (Proto型   │              │  (JSON型    │                 │
│   │   安全)     │              │   安全なし) │                 │
│   └──────┬──────┘              └──────┬──────┘                 │
└──────────┼─────────────────────────────┼───────────────────────┘
           │                             │
           ▼                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Usecase層                                 │
│   ┌─────────────────────┐    ┌─────────────────────────┐       │
│   │  PredictUsecaseImpl │    │ StreamPricesUsecaseImpl │       │
│   └──────────┬──────────┘    └────────────┬────────────┘       │
└──────────────┼─────────────────────────────┼───────────────────┘
               │                             │
               ▼                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Domain層                                  │
│   ┌────────────────┐  ┌────────────────┐  ┌────────────────┐   │
│   │PredictorRepo   │  │ NewsRepository │  │SentimentAnalyzer│  │
│   │   (抽象)       │  │    (抽象)      │  │    (抽象)       │  │
│   └────────┬───────┘  └────────┬───────┘  └────────┬───────┘   │
└────────────┼───────────────────┼───────────────────┼───────────┘
             │                   │                   │
             ▼                   ▼                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Infra層                                  │
│   ┌────────────────┐  ┌────────────────┐  ┌────────────────┐   │
│   │ProphetFinBERT  │  │ NewsAPIRepo    │  │FinBERTAnalyzer │   │
│   │  Predictor     │  │                │  │                │   │
│   └────────────────┘  └────────────────┘  └────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# FinBERTを使用する場合（オプション）
pip install torch transformers
```

## 環境変数

```bash
# .env.example をコピーして設定
cp .env.example .env

# NewsAPI APIキーを設定（https://newsapi.org/ で取得）
export NEWS_API_KEY=your_api_key_here

# ダミー予測器を使用する場合（Prophet + FinBERT をスキップ）
export USE_DUMMY_PREDICTOR=1
```

## Proto生成

```bash
./tools/gen_proto.sh
# または
.venv/bin/python -m grpc_tools.protoc -I./proto --python_out=./app/interface/grpc --grpc_python_out=./app/interface/grpc ./proto/forecast.proto
```

## サーバー起動

### gRPCサーバー

```bash
# ダミー予測器で起動（軽量）
USE_DUMMY_PREDICTOR=1 python app/interface/grpc/server.py

# Prophet + FinBERT で起動
python app/interface/grpc/server.py
```

### RESTサーバー

```bash
uvicorn app.interface.rest.server:app --host 127.0.0.1 --port 8000
```

## テスト

```bash
# 全テスト実行
pytest tests/ -v

# gRPC vs REST ベンチマーク（サーバー自動起動）
pytest tests/test_benchmark.py -v -s

# 型安全性テスト
pytest tests/test_type_safety.py -v

# DDD層別 型安全性テスト（FinBERT統合）
pytest tests/test_usecase_type_safety.py -v -s
```

## gRPC vs REST 比較

### 速度比較

| Metric | gRPC | REST | Winner |
|--------|------|------|--------|
| Elapsed (sec) | 0.65 | 1.72 | gRPC |
| Throughput (rec/s) | 36,000 | 13,600 | gRPC |
| Data size (MB) | 0.56 | 1.37 | gRPC |

**=> gRPC is 2.7x faster than REST**

### 型安全性比較

| 項目 | gRPC | REST (JSON) |
|------|------|-------------|
| 型定義 | .proto で厳密に定義 | なし |
| 型エラー検出 | Interface層（即座） | Domain層（遅延） |
| 入力の型保証 | あり | なし |
| 出力の型保証 | あり | なし |
| バリデーション | Proto が自動実施 | 手動実装が必要 |

## gRPC サービス

### ForecastService

| メソッド | 説明 | RPC タイプ |
|---------|------|-----------|
| `Predict` | 株価予測（FinBERT センチメント分析付き） | Unary |
| `StreamPrices` | 株価ストリーミング | Server Streaming |

### Proto定義（抜粋）

```protobuf
message PredictRequest {
  string symbol = 1;        // "NVDA"
  string as_of_date = 2;    // "2026-01-15"
  int32 horizon_days = 3;   // 30
  repeated Feature features = 4;
}

message PredictResponse {
  string symbol = 1;
  string model_version = 2;
  repeated ForecastPoint points = 3;
  string narrative = 4;
}

message ForecastPoint {
  string date = 1;
  double yhat = 2;        // 型保証: double
  double yhat_lower = 3;
  double yhat_upper = 4;
}
```

## Prophet + FinBERT 予測

### 処理フロー

1. **Prophet**: 過去株価データから時系列予測（ベースライン）
2. **NewsAPI**: 銘柄に関連するニュース記事を取得
3. **FinBERT**: ニュースのセンチメント分析（Positive/Negative/Neutral）
4. **調整**: センチメントスコアで Prophet の予測を調整

### センチメント調整

```
yhat_adjusted = yhat_base * (1 + sentiment_score * weight)
```

- Positive センチメント (+1.0): 予測を上方修正
- Negative センチメント (-1.0): 予測を下方修正
- デフォルト weight: 0.1（±10% の調整幅）
