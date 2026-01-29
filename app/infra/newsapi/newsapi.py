"""
NewsAPI クライアント

金融ニュースを取得するためのクライアント。
https://newsapi.org/ を使用。
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from typing import List, Optional

import requests

from app.domain.news import NewsArticle


class NewsAPIClient:
    """NewsAPI クライアント"""

    BASE_URL = "https://newsapi.org/v2"

    def __init__(self, api_key: Optional[str] = None):
        """
        Args:
            api_key: NewsAPI APIキー。指定しない場合は環境変数 NEWS_API_KEY を使用
        """
        self.api_key = api_key or os.getenv("NEWS_API_KEY", "YOUR_NEWSAPI_KEY")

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
            from_date: 検索開始日（デフォルト: 7日前）
            to_date: 検索終了日（デフォルト: 今日）
            max_articles: 取得する最大記事数

        Returns:
            ニュース記事のリスト
        """
        if to_date is None:
            to_date = date.today()
        if from_date is None:
            from_date = to_date - timedelta(days=7)

        # 銘柄シンボルから会社名を推測（簡易マッピング）
        company_names = {
            "NVDA": "NVIDIA",
            "AAPL": "Apple",
            "GOOGL": "Google",
            "MSFT": "Microsoft",
            "AMZN": "Amazon",
            "META": "Meta",
            "TSLA": "Tesla",
        }
        query = company_names.get(symbol, symbol)

        params = {
            "q": f"{query} stock",
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
            "language": "en",
            "sortBy": "relevancy",
            "pageSize": max_articles,
            "apiKey": self.api_key,
        }

        response = requests.get(
            f"{self.BASE_URL}/everything",
            params=params,
            timeout=10,
        )
        response.raise_for_status()

        data = response.json()

        articles = []
        for article in data.get("articles", []):
            articles.append(NewsArticle(
                title=article.get("title", ""),
                description=article.get("description", "") or "",
                source=article.get("source", {}).get("name", ""),
                published_at=article.get("publishedAt", ""),
                url=article.get("url", ""),
            ))

        return articles
