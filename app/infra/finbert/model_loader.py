"""
FinBERT モデルローダー

外部リソース（models/）との接続を担当するラッパークラス。
"""
from __future__ import annotations

from pathlib import Path
from typing import List

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


class FinBERTModelLoader:
    """FinBERT モデルとの接続ラッパー"""

    MODEL_PATH = Path(__file__).parent / "models"

    def __init__(self):
        """モデルとトークナイザーをロード"""
        self._tokenizer = AutoTokenizer.from_pretrained(str(self.MODEL_PATH))
        self._model = AutoModelForSequenceClassification.from_pretrained(str(self.MODEL_PATH))
        self._model.eval()

        # ラベルマッピング（FinBERTの出力順序）
        self._labels = ["positive", "negative", "neutral"]

    def predict(self, text: str) -> dict:
        """
        テキストのセンチメントを予測

        Args:
            text: 分析対象のテキスト

        Returns:
            dict: {
                "label": str,
                "positive_score": float,
                "negative_score": float,
                "neutral_score": float
            }
        """
        inputs = self._tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True,
        )

        with torch.no_grad():
            outputs = self._model(**inputs)
            probabilities = torch.nn.functional.softmax(outputs.logits, dim=-1)

        probs = probabilities[0].tolist()
        positive_score = probs[0]
        negative_score = probs[1]
        neutral_score = probs[2]

        # 最も高いスコアのラベルを取得
        max_idx = probs.index(max(probs))
        label = self._labels[max_idx]

        return {
            "label": label,
            "positive_score": positive_score,
            "negative_score": negative_score,
            "neutral_score": neutral_score,
        }

    def predict_batch(self, texts: List[str]) -> List[dict]:
        """
        複数テキストのセンチメントを予測

        Args:
            texts: 分析対象のテキストリスト

        Returns:
            予測結果のリスト
        """
        return [self.predict(text) for text in texts]
