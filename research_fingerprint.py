"""Stable research-source fingerprint for reproducible BTC forward observation eras.

SHA256 over line-ending-normalized checked-in signal, market metrics and
risk-sizing Python source. This is NOT a signed release or security attestation:
an attacker capable of changing code can change logs, too. Research metadata
only; never used to authorize live orders.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

SOURCE_FILES = ("research_signals.py", "crypto_market.py", "crypto_risk.py")


def research_source_fingerprint(source_dir: Path | None = None) -> str:
    root = Path(__file__).resolve().parent if source_dir is None else Path(source_dir)
    digest = hashlib.sha256()
    for name in SOURCE_FILES:
        raw = (root / name).read_bytes().replace(b"\r\n", b"\n")
        digest.update(name.encode("ascii"))
        digest.update(b"\x00")
        digest.update(str(len(raw)).encode("ascii"))
        digest.update(b"\x00")
        digest.update(raw)
        digest.update(b"\x00")
    return digest.hexdigest()
