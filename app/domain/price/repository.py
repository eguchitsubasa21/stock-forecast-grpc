"""
Price リポジトリ抽象クラス

ドメイン層でインターフェースを定義し、インフラ層で実装する。
依存性逆転の原則（DIP）により、ドメイン層は外部技術に依存しない。
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from datetime import date
from typing import Iterator

from app.domain.globals.value_object import Symbol
from app.domain.price.entity import PricePoint


class PriceRepository(ABC):
    """価格データリポジトリの抽象クラス"""

    @abstractmethod
    def stream_prices(
        self, symbol: Symbol, start: date, end: date, chunk_size: int
    ) -> Iterator[PricePoint]:
        """
        価格データをストリーミング取得

        Args:
            symbol: 銘柄シンボル
            start: 開始日
            end: 終了日
            chunk_size: チャンクサイズ

        Yields:
            PricePoint: 価格データポイント
        """
        ...
