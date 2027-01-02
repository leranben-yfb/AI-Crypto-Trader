"""Privacy-safe failure taxonomy for PUBLIC Coinbase futures WebSocket research.

Never record raw exchange frames, URLs with parameters, exception messages,
user data, tokens, or connection/credential details. Distinguish expected
data-integrity faults from transport failures without relaxing any risk gate.
"""
from __future__ import annotations

STAGES=frozenset({"CONNECT","SUBSCRIBE","RECEIVE","DECODE","INGEST","PUBLISH","UNKNOWN"})
CHANNELS=frozenset({"l2_data","market_trades","heartbeats","subscriptions",
                    "error","unknown"})


def error_classification(error: Exception, *, stage: str,
                         channel: str | None=None,
                         sequence_num: int | None=None) -> dict:
    """Return an allowlisted diagnostic; *never* copy arbitrary error text."""
    if stage not in STAGES:
        stage="UNKNOWN"
    if channel not in CHANNELS:
        channel="unknown"
    if type(sequence_num) is not int or not 0<=sequence_num<=2**63-1:
        sequence_num=None
    # Match messages ONLY from source-controlled validations. All other raw
    # strings are untrusted (SDK/network errors may expose secrets/URLs).
    message=str(error)
    known=(
        ("Level2 connection sequence gap:", "CONNECTION_SEQUENCE_GAP"),
        ("Broken book must reset", "BOOK_ALREADY_INVALIDATED"),
        ("Missing WebSocket connection sequence", "MISSING_CONNECTION_SEQUENCE"),
        ("Regressing order book event timestamp", "BOOK_EVENT_TIMESTAMP_REGRESSION"),
        ("Invalid level2 UTC event timestamp", "BAD_BOOK_EVENT_TIMESTAMP"),
        ("Invalid level2 UTC timezone", "BAD_BOOK_EVENT_TIMESTAMP"),
        ("Empty or crossed order book", "CROSSED_OR_EMPTY_ORDER_BOOK"),
        ("Invalid level2 event type", "BAD_LEVEL2_EVENT"),
        ("Invalid level2 side", "BAD_LEVEL2_SIDE"),
        ("Invalid level2 numeric data", "BAD_LEVEL2_PRICE_OR_QUANTITY"),
        ("Missing level2 events", "MISSING_LEVEL2_EVENTS"),
        ("Missing level2 updates", "MISSING_LEVEL2_UPDATES"),
        ("Level2 update before initial book snapshot", "LEVEL2_UPDATE_WITHOUT_SNAPSHOT"),
        ("Unexpected level2 product", "WRONG_LEVEL2_PRODUCT"),
        ("Trade belongs to an unexpected product", "WRONG_TRADE_PRODUCT"),
        ("Malformed public trade", "BAD_MARKET_TRADES_PAYLOAD"),
        ("Invalid public trade maker side", "BAD_MARKET_TRADE_SIDE"),
        ("Public trade timestamps are invalid or regress", "TRADE_TIMESTAMP_REGRESSION"),
        ("Public feed error;", "EXCHANGE_SUBSCRIPTION_OR_CHANNEL_ERROR"),
        ("Invalid public WebSocket frame size", "INVALID_PUBLIC_FRAME_SIZE"),
        ("Malformed public WebSocket message", "BAD_WS_MESSAGE"),
    )
    code=next((label for phrase,label in known if message.startswith(phrase)),None)
    if code is None:
        error_name=type(error).__name__
        safe_types={
            "WebSocketTimeoutException":"SOCKET_READ_TIMEOUT",
            "WebSocketConnectionClosedException":"SOCKET_CLOSED",
            "WebSocketBadStatusException":"PUBLIC_WS_HTTP_HANDSHAKE_REJECTED",
            "WebSocketProxyException":"PUBLIC_WS_PROXY_FAILURE",
            "ConnectionResetError":"PUBLIC_WS_CONNECTION_RESET",
            "ConnectionRefusedError":"PUBLIC_WS_CONNECTION_REFUSED",
            "TimeoutError":"PUBLIC_WS_TIMEOUT",
            "JSONDecodeError":"MALFORMED_PUBLIC_WS_JSON",
            "OperationalError":"LOCAL_SAMPLE_ARCHIVE_DATABASE_ERROR",
            "PermissionError":"LOCAL_PUBLIC_STATUS_WRITE_PERMISSION",
        }
        code=safe_types.get(error_name)
        if code is None:
            code=("PUBLIC_WS_TRANSPORT_OR_RUNTIME_"+error_name.upper()[:30]
                  if stage in ("CONNECT","SUBSCRIBE","RECEIVE") else
                  "UNCLASSIFIED_PUBLIC_RESEARCH_FAILURE")
    return {
        "error_code":code,
        "error_stage":stage,
        "error_channel":channel,
        "error_sequence_num":sequence_num,
        "warning":"Sanitized code only. No raw WebSocket payload, SDK exception, credential, or user account."
    }
