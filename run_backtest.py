"""Local historical Coinbase futures research and offline backtest; no order APIs."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from historical_backtest import run_backtest
from historical_data import collect_history, load_history, save_history


def main():
    parser = argparse.ArgumentParser(description="Point-in-time paper-only BTC backtest")
    parser.add_argument("--key-file", type=Path,
                        help="Local read-only CDP key JSON; needed only when collecting history")
    parser.add_argument("--history-file", type=Path,
                        help="Run offline using previously collected local JSON file")
    parser.add_argument("--days", type=int, default=5)
    parser.add_argument("--equity", default="10000", help="Hypothetical paper starting equity USD")
    parser.add_argument("--output", type=Path, default=Path("runtime/backtest_result.json"))
    args = parser.parse_args()
    if (args.key_file is None) == (args.history_file is None):
        parser.error("Supply exactly one of --key-file or --history-file")
    try:
        if args.history_file:
            history = load_history(args.history_file)
        else:
            if not args.key_file.is_file():
                parser.error("Credentials file does not exist")
            from coinbase.rest import RESTClient
            client = RESTClient(key_file=str(args.key_file), timeout=20)
            now = int(datetime.now(timezone.utc).timestamp())
            history = collect_history(client, as_of=now, days=args.days)
            save_history(history, Path("runtime/btc_futures_history.json"))
        result = run_backtest(history, starting_equity=args.equity)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k not in ("journal", "equity_curve")}, indent=2))
        print("Journal saved to:", args.output)
        return 0
    except Exception as exc:
        print(f"Backtest failed ({type(exc).__name__}). No orders sent.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
