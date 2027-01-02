"""Sanitized failures MUST never print raw network or private payloads."""
import unittest

from stream_failure_diagnostics import error_classification


class StreamFailureDiagnosticsTests(unittest.TestCase):
    def test_known_connection_sequence_gap_is_precise(self):
        result=error_classification(
            ValueError("Level2 connection sequence gap: reconnect and await fresh snapshot"),
            stage="INGEST",channel="l2_data",sequence_num=1421)
        self.assertEqual(result["error_code"],"CONNECTION_SEQUENCE_GAP")
        self.assertEqual(result["error_stage"],"INGEST")
        self.assertEqual(result["error_channel"],"l2_data")
        self.assertEqual(result["error_sequence_num"],1421)

    def test_known_order_book_bad_timestamp(self):
        result=error_classification(
            ValueError("Regressing order book event timestamp"),
            stage="INGEST",channel="l2_data",sequence_num=99)
        self.assertEqual(result["error_code"],"BOOK_EVENT_TIMESTAMP_REGRESSION")

    def test_known_trade_payload_errors(self):
        result=error_classification(
            ValueError("Public trade timestamps are invalid or regress"),
            stage="INGEST",channel="market_trades",sequence_num=177)
        self.assertEqual(result["error_code"],"TRADE_TIMESTAMP_REGRESSION")

    def test_untrusted_network_secret_never_written_to_safe_status(self):
        result=error_classification(
            RuntimeError("wss://private.example.com?api_key=DO_NOT_LOG"),
            stage="RECEIVE",channel="unknown")
        self.assertNotIn("DO_NOT_LOG",str(result))
        self.assertNotIn("private.example.com",str(result))
        self.assertEqual(result["error_stage"],"RECEIVE")

    def test_untrusted_channel_metadata_is_sanitized(self):
        result=error_classification(
            ValueError("something"),stage="EVIL",channel="api_key_secret",
            sequence_num=-5)
        self.assertEqual(result["error_channel"],"unknown")
        self.assertEqual(result["error_stage"],"UNKNOWN")
        self.assertIsNone(result["error_sequence_num"])

    def test_connection_close_and_socket_timeout_disambiguated(self):
        Close=type("WebSocketConnectionClosedException",(Exception,),{})
        Timeout=type("WebSocketTimeoutException",(Exception,),{})
        self.assertEqual(error_classification(
            Close(),stage="RECEIVE")["error_code"],"SOCKET_CLOSED")
        self.assertEqual(error_classification(
            Timeout(),stage="RECEIVE")["error_code"],"SOCKET_READ_TIMEOUT")

if __name__=="__main__":
    unittest.main()
