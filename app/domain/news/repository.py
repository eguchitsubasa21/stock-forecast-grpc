"""
ニュースリポジトリ（抽象クラス）
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import List, Optional

from .entity import NewsArticle


class NewsRepository(ABC):
    """ニュース取得の抽象クラス"""

    @abstractmethod
    def get_news_for_symbol(
        self,
        symbol: str,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        max_articles: int = 10,
    ) -> List[NewsArticle]:
        """
        銘柄に関連するニュースを取得

        Args:
            symbol: 銘柄シンボル（例: "NVDA", "AAPL"）
            from_date: 検索開始日
            to_date: 検索終了日
            max_articles: 取得する最大記事数

        Returns:
            ニュース記事のリスト
        """
        pass
