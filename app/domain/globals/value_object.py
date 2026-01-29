"""
グローバルな値オブジェクト

複数のドメインで共通して使用される値オブジェクトを定義。
値オブジェクトは識別子を持たず、エンティティの属性として使用される。
例: 銘柄コード、日数など入力ルールを持つ単純な値。
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class Symbol:
    """
    銘柄シンボル（値オブジェクト）

    株式銘柄を識別するティッカーシンボル。
    例: "NVDA", "AAPL", "GOOGL"
    """
    value: str


@dataclass(frozen=True)
class HorizonDays:
    """
    予測期間（値オブジェクト）

    予測を行う日数を表現する。
    単位を持つ値として、計算や表示に一貫性を持たせる。
    """
    value: int


@dataclass(frozen=True)
class Yhat:
    """
    予測値（値オブジェクト）

    統計学・機械学習における予測値（ŷ）を表現する。
    株価予測の文脈では予測株価を表す。
    単位は予測対象に依存（USD、JPYなど）。
    """
    value: float


@dataclass(frozen=True)
class ModelVersion:
    """
    モデルバージョン（値オブジェクト）

    予測に使用したモデルのバージョン識別子。
    モデルの追跡・管理、A/Bテスト、再現性の確保に使用。
    例: "prophet-v1.0.0", "lstm-2026-01-15"
    """
    value: str
