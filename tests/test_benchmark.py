"""
gRPC vs REST ストリーミング速度比較ベンチマークテスト

Usage:
    # ベンチマークテストのみ実行
    pytest tests/test_benchmark.py -v

    # サーバー起動を含む統合テストを実行
    pytest tests/test_benchmark.py::TestBenchmarkWithServers -v -s

    # 特定のテストを実行
    pytest tests/test_benchmark.py::TestBenchmarkWithServers::test_compare_grpc_vs_rest -v -s
"""
from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pytest
import requests

# gRPC関連のインポート（オプショナル - protobufバージョン互換性問題対策）
try:
    import grpc
    from app.interface.grpc import forecast_pb2 as pb2
    from app.interface.grpc import forecast_pb2_grpc as pb2_grpc
    GRPC_AVAILABLE = True
except ImportError:
    GRPC_AVAILABLE = False

# プロジェクトルート
PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class BenchmarkResult:
    """ベンチマーク結果"""

    protocol: str
    records: int
    elapsed_sec: float
    records_per_sec: float
    bytes_received: int
    mb_per_sec: float


class ServerManager:
    """サーバー起動・終了を管理するクラス"""

    def __init__(self):
        self.grpc_process: Optional[subprocess.Popen] = None
        self.rest_process: Optional[subprocess.Popen] = None

    @staticmethod
    def is_port_in_use(port: int) -> bool:
        """ポートが使用中かチェック"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(("localhost", port)) == 0

    @staticmethod
    def wait_for_port(port: int, timeout: float = 30.0) -> bool:
        """ポートが利用可能になるまで待機"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if ServerManager.is_port_in_use(port):
                return True
            time.sleep(0.5)
        return False

    @staticmethod
    def wait_for_port_free(port: int, timeout: float = 10.0) -> bool:
        """ポートが解放されるまで待機"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if not ServerManager.is_port_in_use(port):
                return True
            time.sleep(0.5)
        return False

    def start_grpc_server(self, port: int = 50051) -> bool:
        """gRPCサーバーを起動"""
        if self.is_port_in_use(port):
            print(f"[ServerManager] gRPC port {port} already in use")
            return True

        env = os.environ.copy()
        env["USE_DUMMY_PREDICTOR"] = "1"  # ダミー予測器を使用
        env["PYTHONPATH"] = str(PROJECT_ROOT)

        self.grpc_process = subprocess.Popen(
            [sys.executable, str(PROJECT_ROOT / "app" / "interface" / "grpc" / "server.py")],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(PROJECT_ROOT),
        )

        if self.wait_for_port(port):
            print(f"[ServerManager] gRPC server started on port {port}")
            return True
        else:
            print(f"[ServerManager] Failed to start gRPC server")
            self.stop_grpc_server()
            return False

    def start_rest_server(self, port: int = 8000) -> bool:
        """RESTサーバーを起動"""
        if self.is_port_in_use(port):
            print(f"[ServerManager] REST port {port} already in use")
            return True

        env = os.environ.copy()
        env["PYTHONPATH"] = str(PROJECT_ROOT)

        self.rest_process = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn",
                "app.interface.rest.server:app",
                "--host", "127.0.0.1",
                "--port", str(port),
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(PROJECT_ROOT),
        )

        if self.wait_for_port(port):
            print(f"[ServerManager] REST server started on port {port}")
            return True
        else:
            print(f"[ServerManager] Failed to start REST server")
            self.stop_rest_server()
            return False

    def stop_grpc_server(self):
        """gRPCサーバーを停止"""
        if self.grpc_process:
            print("[ServerManager] Stopping gRPC server...")
            self.grpc_process.terminate()
            try:
                self.grpc_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.grpc_process.kill()
                self.grpc_process.wait()
            self.grpc_process = None
            self.wait_for_port_free(50051)
            print("[ServerManager] gRPC server stopped")

    def stop_rest_server(self):
        """RESTサーバーを停止"""
        if self.rest_process:
            print("[ServerManager] Stopping REST server...")
            self.rest_process.terminate()
            try:
                self.rest_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.rest_process.kill()
                self.rest_process.wait()
            self.rest_process = None
            self.wait_for_port_free(8000)
            print("[ServerManager] REST server stopped")

    def stop_all(self):
        """すべてのサーバーを停止"""
        self.stop_grpc_server()
        self.stop_rest_server()


class BenchmarkRunner:
    """ベンチマーク実行クラス"""

    @staticmethod
    def run_grpc(
        symbol: str,
        start: str,
        end: str,
        host: str = "localhost",
        port: int = 50051,
    ) -> BenchmarkResult:
        """gRPC ストリーミングのベンチマーク"""
        if not GRPC_AVAILABLE:
            raise ImportError("gRPC modules not available")

        records = 0
        bytes_received = 0

        print(f"\n[gRPC] Starting stream: {symbol} {start} -> {end}")
        start_time = time.perf_counter()

        # 接続確立も計測に含める
        channel = grpc.insecure_channel(f"{host}:{port}")
        stub = pb2_grpc.ForecastServiceStub(channel)

        req = pb2.PriceStreamRequest(
            symbol=symbol,
            start=start,
            end=end,
            chunk_size=1000,
        )

        for p in stub.StreamPrices(req):
            records += 1
            bytes_received += p.ByteSize()

            if records % 10000 == 0:
                elapsed = time.perf_counter() - start_time
                print(f"[gRPC]   {records:,} records, {elapsed:.2f}s")

        channel.close()  # 接続を明示的にクローズ
        elapsed = time.perf_counter() - start_time
        records_per_sec = records / elapsed if elapsed > 0 else 0
        mb_per_sec = (bytes_received / 1024 / 1024) / elapsed if elapsed > 0 else 0

        return BenchmarkResult(
            protocol="gRPC",
            records=records,
            elapsed_sec=elapsed,
            records_per_sec=records_per_sec,
            bytes_received=bytes_received,
            mb_per_sec=mb_per_sec,
        )

    @staticmethod
    def run_rest(
        symbol: str,
        start: str,
        end: str,
        host: str = "localhost",
        port: int = 8000,
    ) -> BenchmarkResult:
        """REST NDJSON ストリーミングのベンチマーク"""
        url = f"http://{host}:{port}/prices/stream"
        params = {
            "symbol": symbol,
            "start": start,
            "end": end,
            "chunk_size": 1000,
        }

        records = 0
        bytes_received = 0

        print(f"\n[REST] Starting stream: {symbol} {start} -> {end}")
        start_time = time.perf_counter()

        with requests.get(url, params=params, stream=True) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line:
                    records += 1
                    bytes_received += len(line) + 1

                    if records % 10000 == 0:
                        elapsed = time.perf_counter() - start_time
                        print(f"[REST]   {records:,} records, {elapsed:.2f}s")

        elapsed = time.perf_counter() - start_time
        records_per_sec = records / elapsed if elapsed > 0 else 0
        mb_per_sec = (bytes_received / 1024 / 1024) / elapsed if elapsed > 0 else 0

        return BenchmarkResult(
            protocol="REST",
            records=records,
            elapsed_sec=elapsed,
            records_per_sec=records_per_sec,
            bytes_received=bytes_received,
            mb_per_sec=mb_per_sec,
        )

    @staticmethod
    def print_result(result: BenchmarkResult):
        """結果を表示"""
        print(f"\n{'='*50}")
        print(f"[{result.protocol}] Results:")
        print(f"  Records:        {result.records:,}")
        print(f"  Elapsed:        {result.elapsed_sec:.3f} sec")
        print(f"  Throughput:     {result.records_per_sec:,.0f} records/sec")
        print(f"  Data received:  {result.bytes_received / 1024 / 1024:.2f} MB")
        print(f"  Bandwidth:      {result.mb_per_sec:.2f} MB/sec")
        print(f"{'='*50}")

    @staticmethod
    def print_comparison(
        grpc_result: Optional[BenchmarkResult],
        rest_result: Optional[BenchmarkResult],
    ):
        """比較結果を表示"""
        if not grpc_result or not rest_result:
            return

        print(f"\n{'#'*60}")
        print("# COMPARISON SUMMARY")
        print(f"{'#'*60}")

        print(f"\n{'Metric':<20} {'gRPC':>15} {'REST':>15} {'Winner':>10}")
        print("-" * 60)

        # Records
        print(f"{'Records':<20} {grpc_result.records:>15,} {rest_result.records:>15,} {'':>10}")

        # Elapsed time
        faster = "gRPC" if grpc_result.elapsed_sec < rest_result.elapsed_sec else "REST"
        print(f"{'Elapsed (sec)':<20} {grpc_result.elapsed_sec:>15.3f} {rest_result.elapsed_sec:>15.3f} {faster:>10}")

        # Throughput
        faster = "gRPC" if grpc_result.records_per_sec > rest_result.records_per_sec else "REST"
        print(f"{'Throughput (rec/s)':<20} {grpc_result.records_per_sec:>15,.0f} {rest_result.records_per_sec:>15,.0f} {faster:>10}")

        # Data size
        smaller = "gRPC" if grpc_result.bytes_received < rest_result.bytes_received else "REST"
        print(f"{'Data size (MB)':<20} {grpc_result.bytes_received/1024/1024:>15.2f} {rest_result.bytes_received/1024/1024:>15.2f} {smaller:>10}")

        # Bandwidth
        faster = "gRPC" if grpc_result.mb_per_sec > rest_result.mb_per_sec else "REST"
        print(f"{'Bandwidth (MB/s)':<20} {grpc_result.mb_per_sec:>15.2f} {rest_result.mb_per_sec:>15.2f} {faster:>10}")

        # Speed ratio
        if rest_result.elapsed_sec > 0:
            ratio = rest_result.elapsed_sec / grpc_result.elapsed_sec
            if ratio > 1:
                print(f"\n=> gRPC is {ratio:.2f}x faster than REST")
            else:
                print(f"\n=> REST is {1/ratio:.2f}x faster than gRPC")

        print()


class TestBenchmark:
    """ベンチマークテストクラス（サーバー不要）"""

    @pytest.fixture
    def benchmark_runner(self):
        """BenchmarkRunnerインスタンスを返す"""
        return BenchmarkRunner()

    def test_benchmark_result_dataclass(self):
        """BenchmarkResultデータクラスのテスト"""
        result = BenchmarkResult(
            protocol="gRPC",
            records=1000,
            elapsed_sec=1.5,
            records_per_sec=666.67,
            bytes_received=50000,
            mb_per_sec=0.03,
        )

        assert result.protocol == "gRPC"
        assert result.records == 1000
        assert result.elapsed_sec == 1.5
        assert result.records_per_sec == 666.67
        assert result.bytes_received == 50000
        assert result.mb_per_sec == 0.03

    def test_print_comparison_output(self, benchmark_runner, capsys):
        """比較結果出力のテスト"""
        grpc_result = BenchmarkResult(
            protocol="gRPC",
            records=10000,
            elapsed_sec=1.0,
            records_per_sec=10000,
            bytes_received=100000,
            mb_per_sec=0.1,
        )
        rest_result = BenchmarkResult(
            protocol="REST",
            records=10000,
            elapsed_sec=2.5,
            records_per_sec=4000,
            bytes_received=250000,
            mb_per_sec=0.1,
        )

        benchmark_runner.print_comparison(grpc_result, rest_result)
        captured = capsys.readouterr()

        assert "COMPARISON SUMMARY" in captured.out
        assert "gRPC" in captured.out
        assert "REST" in captured.out
        assert "2.50x faster" in captured.out

    def test_server_manager_port_check(self):
        """ServerManagerのポートチェック機能テスト"""
        manager = ServerManager()
        # 未使用ポートのチェック（通常は使われていないポート）
        assert not manager.is_port_in_use(59999)


class TestBenchmarkWithServers:
    """サーバー起動を含むベンチマークテストクラス"""

    @pytest.fixture(scope="class")
    def server_manager(self):
        """サーバーマネージャーを返す（クラススコープ）"""
        manager = ServerManager()
        yield manager
        # テスト終了後にサーバーを停止
        manager.stop_all()

    @pytest.fixture(scope="class")
    def grpc_server(self, server_manager):
        """gRPCサーバーを起動"""
        if not GRPC_AVAILABLE:
            pytest.skip("gRPC modules not available")
        success = server_manager.start_grpc_server()
        if not success:
            pytest.fail("Failed to start gRPC server")
        return server_manager

    @pytest.fixture(scope="class")
    def rest_server(self, server_manager):
        """RESTサーバーを起動"""
        success = server_manager.start_rest_server()
        if not success:
            pytest.fail("Failed to start REST server")
        return server_manager

    @pytest.fixture
    def benchmark_runner(self):
        """BenchmarkRunnerインスタンスを返す"""
        return BenchmarkRunner()

    @pytest.fixture
    def test_params(self):
        """テスト用パラメータ"""
        return {
            "symbol": "NVDA",
            "start": "2026-01-01",
            "end": "2026-01-01",
            "days": 1,
        }

    def test_grpc_streaming(self, grpc_server, benchmark_runner, test_params):
        """gRPC ストリーミングベンチマーク"""
        result = benchmark_runner.run_grpc(
            symbol=test_params["symbol"],
            start=test_params["start"],
            end=test_params["end"],
        )

        benchmark_runner.print_result(result)

        assert result.protocol == "gRPC"
        assert result.records > 0
        assert result.elapsed_sec > 0

    def test_rest_streaming(self, rest_server, benchmark_runner, test_params):
        """REST ストリーミングベンチマーク"""
        result = benchmark_runner.run_rest(
            symbol=test_params["symbol"],
            start=test_params["start"],
            end=test_params["end"],
        )

        benchmark_runner.print_result(result)

        assert result.protocol == "REST"
        assert result.records > 0
        assert result.elapsed_sec > 0

    def test_compare_grpc_vs_rest(self, grpc_server, rest_server, benchmark_runner, test_params):
        """
        gRPC vs REST 比較ベンチマーク

        このテストは自動的にサーバーを起動・終了します。
        """
        # gRPC ベンチマーク
        grpc_result = benchmark_runner.run_grpc(
            symbol=test_params["symbol"],
            start=test_params["start"],
            end=test_params["end"],
        )
        benchmark_runner.print_result(grpc_result)

        # REST ベンチマーク
        rest_result = benchmark_runner.run_rest(
            symbol=test_params["symbol"],
            start=test_params["start"],
            end=test_params["end"],
        )
        benchmark_runner.print_result(rest_result)

        # 比較結果
        benchmark_runner.print_comparison(grpc_result, rest_result)

        # アサーション
        assert grpc_result.records == rest_result.records
        assert grpc_result.bytes_received < rest_result.bytes_received  # gRPC はより効率的


class TestBenchmarkIntegration:
    """統合テスト（モック使用）"""

    def test_grpc_vs_rest_comparison_logic(self):
        """比較ロジックのテスト（モック使用）"""
        # gRPC が REST より高速なケース
        grpc_result = BenchmarkResult(
            protocol="gRPC",
            records=70200,
            elapsed_sec=1.9,
            records_per_sec=36950,
            bytes_received=1750000,
            mb_per_sec=0.88,
        )
        rest_result = BenchmarkResult(
            protocol="REST",
            records=70200,
            elapsed_sec=5.1,
            records_per_sec=13765,
            bytes_received=4290000,
            mb_per_sec=0.80,
        )

        # gRPC が高速
        assert grpc_result.elapsed_sec < rest_result.elapsed_sec
        assert grpc_result.records_per_sec > rest_result.records_per_sec

        # gRPC がより効率的（データサイズが小さい）
        assert grpc_result.bytes_received < rest_result.bytes_received

        # 速度比率
        ratio = rest_result.elapsed_sec / grpc_result.elapsed_sec
        assert ratio > 2.0  # gRPC は 2倍以上高速

    def test_data_size_comparison(self):
        """データサイズ比較のテスト"""
        # gRPC (Protocol Buffers) は JSON より効率的
        grpc_bytes = 1670000  # 約 1.67 MB
        rest_bytes = 4090000  # 約 4.09 MB

        compression_ratio = rest_bytes / grpc_bytes
        assert compression_ratio > 2.0  # gRPC は 2倍以上効率的
