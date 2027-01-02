"""Tests that an observed shadow signal cannot fill before it was seen."""
import unittest
from datetime import datetime, timezone

from shadow_paper_replay import observed_signals, replay_observed_signals

AS_OF = 200 * 86400
STEP = 900


def utc(unix):
    return datetime.fromtimestamp(unix, tz=timezone.utc).isoformat()


def history(count=14):
    rows = {}
    for tf, seconds in (("15m", 900), ("1h", 3600), ("4h", 14400), ("1d", 86400)):
        bars = []
        for k in range(count):
            start = AS_OF - count * seconds + k * seconds
            bars.append({"start": str(start), "open": "50000", "high": "50050",
                         "low": "49950", "close": "50010", "volume": "100"})
        rows[tf] = bars
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": utc(AS_OF), "research_days": 1, "timeframes": rows}


def signal(close, seen, *, action="WATCH_LONG", setup=True):
    e = {"bar_close_unix": close, "bar_close_utc": utc(close),
         "observed_utc": utc(seen), "research_only": True,
         "action": action, "model": "BTC_RESEARCH", "reasons": []}
    if setup:
        e["hypothetical_setup"] = {
            "reference_price": "50000", "hypothetical_stop": "49000",
            "hypothetical_target": "51000"
        }
    return e


def journal(entries):
    return {"schema": 1, "entries": entries}


class ObservedReplayTests(unittest.TestCase):
    def test_no_retroactive_fill_before_observation(self):
        close = AS_OF - 12 * STEP
        seen = close + 60
        result = replay_observed_signals(history(), journal([signal(close, seen)]))
        entries = [e for e in result["events"] if e["type"] == "ENTRY"]
        self.assertEqual(len(entries), 1)
        # Because the 15m candle opening at close was already underway
        # when the signal was observed, earliest eligible open is close+900.
        self.assertEqual(entries[0]["time"], close + STEP)
        self.assertEqual(result["simulator"]["closed_trades"], 0)

    def test_missing_observation_time_is_never_filled(self):
        close = AS_OF - 12 * STEP
        old = signal(close, close+10)
        del old["observed_utc"]
        result = replay_observed_signals(history(), journal([old]))
        self.assertEqual(result["skipped"]["legacy_missing_observation_time"], 1)
        self.assertFalse(result["simulator"]["has_position"])

    def test_flat_decision_never_creates_position(self):
        close = AS_OF - 12 * STEP
        result = replay_observed_signals(
            history(), journal([signal(close, close+10, action="FLAT", setup=False)]))
        self.assertEqual(result["skipped"]["flat"], 1)
        self.assertFalse(result["simulator"]["has_position"])

    def test_late_observation_not_backfilled(self):
        close = AS_OF - 12 * STEP
        result = replay_observed_signals(history(),
                  journal([signal(close, close+STEP+1)]))
        self.assertEqual(result["skipped"]["late_observation"], 1)
        self.assertEqual(result["simulator"]["closed_trades"], 0)

    def test_future_signal_awaits_market_bars(self):
        result = replay_observed_signals(history(),
                  journal([signal(AS_OF, AS_OF+10)]))
        self.assertEqual(result["awaiting_future_bars"], 1)
        self.assertFalse(result["simulator"]["has_position"])

    def test_observation_before_candle_end_rejected(self):
        with self.assertRaises(ValueError):
            observed_signals(journal([signal(AS_OF-STEP, AS_OF-STEP-1)]))

    def test_duplicate_timestamp_rejected(self):
        s = signal(AS_OF-STEP, AS_OF-STEP+2)
        with self.assertRaises(ValueError):
            observed_signals(journal([s, s]))

    def test_no_paper_order_authority(self):
        import shadow_paper_replay
        self.assertFalse(hasattr(shadow_paper_replay, "RESTClient"))
        self.assertFalse(hasattr(shadow_paper_replay, "create_order"))


if __name__ == "__main__":
    unittest.main()
