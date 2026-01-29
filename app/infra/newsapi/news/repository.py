"""
NewsAPI ニュースリポジトリ実装クラス

ドメイン層の NewsRepository を継承し、
NewsAPIClient を使用して外部APIと接続する。
"""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from app.domain.news import NewsArticle
from app.domain.news.repository import NewsRepository

from ..newsapi import NewsAPIClient


class NewsAPIRepository(NewsRepository):
    """NewsAPI を使用したニュースリポジトリの実装クラス"""

    def __init__(self, api_key: Optional[str] = None):
        """NewsAPIClient を初期化"""
        self._client = NewsAPIClient(api_key)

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
        return self._client.get_news_for_symbol(
            symbol=symbol,
            from_date=from_date,
            to_date=to_date,
            max_articles=max_articles,
        )
