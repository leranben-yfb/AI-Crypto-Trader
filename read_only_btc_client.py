"""Explicit narrow read-only BTC market SDK facade.

Purpose: accidental order calls from research code fail at the client boundary.
Only a known Coinbase US CDE BTC contract's public/authorized market reads
are exposed. This is a code hygiene boundary, NOT a security sandbox: Python
code with access to credentials or to the underlying SDK can bypass it.
Always use an actual view-only credential with no trading/withdrawal grants.
"""
from __future__ import annotations

from crypto_market import COINBASE_GRANULARITY, PRODUCT_ID


class ReadOnlyBtcMarketClient:
    __slots__ = ("_source",)

    def __init__(self, source):
        if isinstance(source, ReadOnlyBtcMarketClient):
            raise ValueError("Already restricted to a BTC read-only client")
        self._source = source

    def get_candles(self, *, product_id: str, start: str,
                    end: str, granularity: str, limit: int):
        if product_id != PRODUCT_ID:
            raise ValueError("BTC research market access is restricted to its exact CDE contract")
        if granularity not in COINBASE_GRANULARITY.values():
            raise ValueError("Unsupported read-only candle granularity")
        return self._source.get_candles(
            product_id=product_id, start=start, end=end,
            granularity=granularity, limit=limit)

    def get_product(self, product_id: str):
        if product_id != PRODUCT_ID:
            raise ValueError("BTC research contract lookup is restricted")
        return self._source.get_product(product_id)


def read_only_btc(client):
    if isinstance(client, ReadOnlyBtcMarketClient):
        return client
    return ReadOnlyBtcMarketClient(client)
