"""
価格ストリーミングユースケース
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Iterator

from app.domain.globals.value_object import Symbol
from app.domain.price.entity import PricePoint
from app.domain.price.repository import PriceRepository


class StreamPricesUsecase(ABC):
    """価格ストリーミングユースケース（抽象クラス）"""

    @abstractmethod
    def execute(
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
            chunk_size: チャンクサイズ

        Yields:
            PricePoint: 価格データポイント
        """
        pass


@dataclass
class StreamPricesUsecaseImpl(StreamPricesUsecase):
    """価格ストリーミングユースケース（実装クラス）"""

    repo: PriceRepository

    def execute(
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
            chunk_size: チャンクサイズ

        Yields:
            PricePoint: 価格データポイント
        """
        return self.repo.stream_prices(symbol, start, end, chunk_size)
