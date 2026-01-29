"""
gRPC インターフェース層

自動生成ファイル（grpc_tools.protoc により proto/forecast.proto から生成）:
- forecast_pb2.py      : メッセージ定義（データ構造 - PredictRequest, PredictResponse 等）
- forecast_pb2_grpc.py : サービス定義（RPC通信 - ForecastServiceServicer, ForecastServiceStub 等）

手動作成ファイル:
- server.py : gRPCサーバー実装
- mapper.py : Proto ↔ Domain 変換
"""
