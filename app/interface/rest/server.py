"""
REST NDJSON ストリーミングサーバー

Usage:
    uvicorn app.interface.rest.server:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Iterator

# プロジェクトルートをパスに追加
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse

from app.domain.globals.value_object import Symbol
from app.interface.grpc.mapper import parse_date
from app.infra.yahoo_finance import YahooFinancePriceRepository
from app.usecase.stream_prices_usecase import StreamPricesUsecaseImpl

app = FastAPI(title="REST NDJSON Stream Server")

repo = YahooFinancePriceRepository()
uc = StreamPricesUsecaseImpl(repo=repo)


def iter_ndjson(symbol: str, start: str, end: str, chunk_size: int) -> Iterator[bytes]:
    """NDJSON形式でストリーミング"""
    sym = Symbol(symbol)
    s = parse_date(start)
    e = parse_date(end)

    for p in uc.execute(sym, s, e, chunk_size):
        line = json.dumps(
            {"ts_unix_ms": p.ts_unix_ms, "close": p.close, "volume": p.volume},
            separators=(",", ":"),
            ensure_ascii=False,
        )
        yield (line + "\n").encode("utf-8")


@app.get("/prices/stream")
def stream_prices(
    symbol: str = Query(..., examples=["NVDA"]),
    start: str = Query(..., examples=["2026-01-01"]),
    end: str = Query(..., examples=["2026-12-31"]),
    chunk_size: int = Query(1000, ge=1, le=100000),
):
    """価格データをNDJSON形式でストリーミング"""
    gen = iter_ndjson(symbol, start, end, chunk_size)
    return StreamingResponse(gen, media_type="application/x-ndjson")
