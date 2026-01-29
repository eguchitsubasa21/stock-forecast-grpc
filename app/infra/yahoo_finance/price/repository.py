"""
Yahoo Finance 価格リポジトリ実装クラス

ドメイン層の PriceRepository を継承し、
YahooFinanceClient を使用して外部APIと接続する。
"""
from __future__ import annotations

from datetime import date
from typing import Iterator

from app.domain.globals.value_object import Symbol
from app.domain.price.entity import PricePoint
from app.domain.price.repository import PriceRepository

from ..yahoo_finance import YahooFinanceClient


class YahooFinancePriceRepository(PriceRepository):
    """Yahoo Finance を使用した価格リポジトリの実装クラス"""

    def __init__(self, interval: str = "1s"):
        """
        YahooFinanceClient を初期化

        Args:
            interval: 足の間隔（"1s", "1m", "1h", "1d"）
        """
        self._client = YahooFinanceClient()
        self._interval = interval

    def stream_prices(
        self,
        symbol: Symbol,
        start: date,
        end: date,
        chunk_size: int,
    ) -> Iterator[PricePoint]:
        """
        価格データをストリーミング取得

        Args:
            symbol: 銘柄シンボル
            start: 開始日
            end: 終了日
            chunk_size: チャンクサイズ（未使用だが互換性のため残す）

        Yields:
            PricePoint: 価格データポイント
        """
        for raw_data in self._client.fetch_prices(
            symbol=symbol.value,
            start=start,
            end=end,
            interval=self._interval,
        ):
            yield PricePoint(
                ts_unix_ms=raw_data.ts_unix_ms,
                close=raw_data.close,
                volume=raw_data.volume,
            )
