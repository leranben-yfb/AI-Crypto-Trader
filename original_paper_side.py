"""Read only the SIDE of a current original fixed-stop simulated BTC position.

This reader NEVER opens the paper database in writable mode, never modifies
the stop/target and never queries brokerage accounts. Only enough public-safe
position context to classify same-contract flow as adverse is exposed.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import quote
from persistent_paper import _load


def inspect_original_paper_side(path: Path) -> dict:
    output={"mode":"LOCAL_FIXED_BTC_PAPER_POSITION_READ_ONLY",
            "trade_authorized":False,
            "open_simulated_position":False,"side":None}
    path=Path(path)
    if not path.is_file():
        return output
    uri="file:"+quote(str(path.resolve()).replace("\\","/"),safe="/:")+"?mode=ro"
    db=sqlite3.connect(uri,uri=True,timeout=3)
    try:
        db.execute("BEGIN")
        row=db.execute("SELECT state FROM account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Missing original hypothetical paper account state")
        simulator,_=_load(row[0])
        db.execute("COMMIT")
    finally:
        db.close()
    return {**output,
            "open_simulated_position":simulator.position is not None,
            "side":simulator.position.side if simulator.position else None}
