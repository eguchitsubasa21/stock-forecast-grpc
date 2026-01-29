"""
Feature ドメインのエンティティ

特徴量セットを定義。予測モデルへの入力として使用される。
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class FeatureSet:
    """
    特徴量セット（エンティティ）

    予測モデルに渡す特徴量の集合を表現する。
    複数の特徴量（名前と値のペア）を持ち、予測精度に影響を与える。
    """
    values: Dict[str, float]
