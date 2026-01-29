"""
Price ドメインのエンティティ

価格データポイントを定義。株価のストリーミングデータとして使用される。
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class PricePoint:
    """
    価格データポイント（エンティティ）

    1時点の価格情報を表現する。タイムスタンプで識別される。
    ストリーミング配信やバッチ処理で使用される。
    """
    ts_unix_ms: int  # Unix タイムスタンプ（ミリ秒）
    close: float     # 終値
    volume: float    # 出来高
