"""
Yahoo Finance クライアント

外部リソース（Yahoo Finance API）との接続を担当するラッパークラス。
現在はダミーデータを生成（将来的にYahoo Finance APIに置換可能）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Iterator


@dataclass(frozen=True)
class RawPriceData:
    """Yahoo Finance から取得する生の価格データ"""

    ts_unix_ms: int
    close: float
    volume: float


class YahooFinanceClient:
    """Yahoo Finance クライアント（外部接続ラッパー）"""

    # 市場時間の設定（NYSE: 9:30-16:00 EST）
    MARKET_OPEN_HOUR = 9
    MARKET_OPEN_MINUTE = 30
    MARKET_CLOSE_HOUR = 16
    MARKET_CLOSE_MINUTE = 0

    def __init__(self):
        """クライアントの初期化"""
        pass

    def fetch_prices(
        self,
        symbol: str,
        start: date,
        end: date,
        interval: str = "1s",
    ) -> Iterator[RawPriceData]:
        """
        価格データを取得（現在はダミーデータを生成）

        Args:
            symbol: 銘柄シンボル（例: "NVDA"）
            start: 開始日
            end: 終了日
            interval: 足の間隔（"1s", "1m", "1h", "1d"）

        Yields:
            RawPriceData: 価格データ

        Note:
            現在はダミーデータを生成。
            将来的にYahoo Finance API（yfinance, curl_cffi）に置換可能。
        """
        # インターバルに応じた時間差分
        interval_delta = self._get_interval_delta(interval)

        current_date = start
        price = 100.0

        while current_date <= end:
            # 各日の市場オープン時間から開始
            dt = datetime(
                current_date.year,
                current_date.month,
                current_date.day,
                self.MARKET_OPEN_HOUR,
                self.MARKET_OPEN_MINUTE,
                0,
                tzinfo=timezone.utc,
            )
            market_close = datetime(
                current_date.year,
                current_date.month,
                current_date.day,
                self.MARKET_CLOSE_HOUR,
                self.MARKET_CLOSE_MINUTE,
                0,
                tzinfo=timezone.utc,
            )

            # インターバルごとにデータを生成
            while dt < market_close:
                # 価格の微小変動（ランダムウォーク的な動き）
                price += random.uniform(-0.01, 0.01)
                price = max(price, 1.0)

                volume = random.randint(100, 10000)

                yield RawPriceData(
                    ts_unix_ms=int(dt.timestamp() * 1000),
                    close=round(price, 4),
                    volume=float(volume),
                )

                dt += interval_delta

            # 次の日へ
            current_date += timedelta(days=1)

    def _get_interval_delta(self, interval: str) -> timedelta:
        """インターバル文字列を timedelta に変換"""
        interval_map = {
            "1s": timedelta(seconds=1),
            "1m": timedelta(minutes=1),
            "5m": timedelta(minutes=5),
            "15m": timedelta(minutes=15),
            "30m": timedelta(minutes=30),
            "1h": timedelta(hours=1),
            "1d": timedelta(days=1),
        }
        return interval_map.get(interval, timedelta(seconds=1))
