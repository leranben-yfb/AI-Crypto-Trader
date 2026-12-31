"""Pure, simulation-only BTC order lifecycle for failure-drill research.

No exchange SDK, credentials, network, order submission or live authorization.
Models the minimum safety state transitions that a FUTURE verified exchange
adapter would need: stable client IDs, uncertain acknowledgments, partial
fills and authoritative reconciliation before any retry.

Not a real broker order manager or protective-stop implementation.
"""
from __future__ import annotations

import re
from copy import deepcopy

ACTIVE = {"SUBMITTED", "ACKNOWLEDGED", "PARTIAL_FILL", "UNKNOWN_SUBMISSION"}
TERMINAL = {"FILLED", "CANCELED", "REJECTED"}
STATUSES = ACTIVE | TERMINAL | {"DRAFT"}


def plan(client_id: str, side: str, contracts: int) -> dict:
    if not isinstance(client_id, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{7,63}", client_id) is None:
        raise ValueError("Invalid simulated client order ID")
    if side not in ("BUY", "SELL") or type(contracts) is not int or contracts <= 0:
        raise ValueError("Invalid simulated side or whole-contract quantity")
    return {
        "mode": "OFFLINE_ORDER_LIFECYCLE_DRILL",
        "client_id": client_id,
        "side": side,
        "contracts": contracts,
        "filled_contracts": 0,
        "status": "DRAFT",
        "exchange_id": None,
        "seen_fill_ids": [],
        "events_applied": 0,
        "trade_authorized": False,
    }


def evolve(previous: dict, event: dict) -> dict:
    """Apply a distinct, ordered simulated event without modifying input."""
    if previous.get("mode") != "OFFLINE_ORDER_LIFECYCLE_DRILL" or previous.get("trade_authorized") is not False:
        raise ValueError("Live or malformed order state prohibited")
    if not isinstance(event, dict):
        raise ValueError("Event must be an object")
    state = deepcopy(previous)
    status = state.get("status")
    if status not in STATUSES or type(state.get("contracts")) is not int or state["contracts"] <= 0:
        raise ValueError("Invalid simulated lifecycle state")
    if type(state.get("filled_contracts")) is not int or not 0 <= state["filled_contracts"] <= state["contracts"]:
        raise ValueError("Invalid simulated filled quantity")
    if type(state.get("events_applied")) is not int or state["events_applied"] < 0:
        raise ValueError("Invalid lifecycle event counter")
    if not isinstance(state.get("seen_fill_ids"), list) or len(set(state["seen_fill_ids"])) != len(state["seen_fill_ids"]):
        raise ValueError("Invalid simulated fill IDs")
    if status in TERMINAL:
        raise ValueError("Terminal simulated order cannot accept further events")
    if event.get("client_id") != state["client_id"]:
        raise ValueError("Client ID mismatch")
    kind = event.get("kind")
    if kind == "SIMULATE_SEND":
        if status != "DRAFT":
            raise ValueError("Never submit or retry an existing simulated order")
        state["status"] = "SUBMITTED"
    elif kind == "SUBMISSION_UNCERTAIN":
        if status != "SUBMITTED":
            raise ValueError("Unknown acknowledgment only follows a simulated send")
        state["status"] = "UNKNOWN_SUBMISSION"
    elif kind == "ACK":
        if status not in ("SUBMITTED", "ACKNOWLEDGED", "PARTIAL_FILL"):
            raise ValueError("Uncertain order requires authoritative reconciliation, not optimistic acknowledgment")
        exchange_id = event.get("exchange_id")
        if not isinstance(exchange_id, str) or not exchange_id.strip():
            raise ValueError("Missing simulated exchange reference")
        if state["exchange_id"] is not None and exchange_id != state["exchange_id"]:
            raise ValueError("Conflicting exchange order reference")
        state["exchange_id"] = exchange_id
        state["status"] = "PARTIAL_FILL" if state["filled_contracts"] else "ACKNOWLEDGED"
    elif kind == "FILL":
        if status not in ("ACKNOWLEDGED", "PARTIAL_FILL"):
            raise ValueError("Cannot accept simulated fill without verified acknowledgment")
        fill_id = event.get("fill_id")
        quantity = event.get("contracts")
        if not isinstance(fill_id, str) or not fill_id.strip():
            raise ValueError("Missing simulated fill identity")
        if fill_id in state["seen_fill_ids"]:
            raise ValueError("Duplicate simulated fill must not affect position")
        if type(quantity) is not int or quantity <= 0 or state["filled_contracts"] + quantity > state["contracts"]:
            raise ValueError("Invalid or overfilling simulated execution")
        state["seen_fill_ids"].append(fill_id)
        state["filled_contracts"] += quantity
        state["status"] = "FILLED" if state["filled_contracts"] == state["contracts"] else "PARTIAL_FILL"
    elif kind == "REJECT":
        if status not in ("SUBMITTED", "ACKNOWLEDGED"):
            raise ValueError("Unknown/partially filled order cannot be safely called rejected")
        state["status"] = "REJECTED"
    elif kind == "CANCEL_CONFIRMED":
        if status not in ("ACKNOWLEDGED", "PARTIAL_FILL"):
            raise ValueError("A cancel request is not a confirmed cancellation")
        if event.get("authoritative") is not True:
            raise ValueError("Confirmed cancellation needs authoritative simulated confirmation")
        state["status"] = "CANCELED"
    elif kind == "RECONCILE":
        if status != "UNKNOWN_SUBMISSION":
            raise ValueError("Reconciliation event only applies to uncertain submissions")
        if event.get("authoritative") is not True:
            raise ValueError("Reconciliation requires an explicit authoritative simulation fixture")
        result = event.get("exchange_status")
        if result == "NOT_FOUND":
            # NOT_FOUND may be eventually consistent. Never resubmit the same
            # or a different client ID automatically after an uncertain send.
            state["status"] = "UNKNOWN_SUBMISSION"
        elif result == "ACCEPTED":
            eid = event.get("exchange_id")
            if not isinstance(eid, str) or not eid.strip():
                raise ValueError("Reconciled acceptance requires an exchange reference")
            state["exchange_id"] = eid
            state["status"] = "ACKNOWLEDGED"
        elif result == "REJECTED":
            state["status"] = "REJECTED"
        else:
            raise ValueError("Unrecognized reconciliation status")
    else:
        raise ValueError("Unsupported simulated order lifecycle event")
    state["events_applied"] += 1
    state["trade_authorized"] = False
    return state


def simulated_order_gate(state: dict) -> dict:
    """No permission ever: illustrate whether operational identity is resolved."""
    if state.get("mode") != "OFFLINE_ORDER_LIFECYCLE_DRILL":
        raise ValueError("Invalid drill state")
    uncertain = state.get("status") == "UNKNOWN_SUBMISSION"
    return {
        "mode": "OFFLINE_ORDER_LIFECYCLE_DRILL",
        "status": state.get("status"),
        "unresolved_submission": uncertain,
        "may_submit_real_order": False,
        "may_auto_retry": False,
        "trade_authorized": False,
        "notice": "Simulation only. Broker orders, venue positions, reduce-only checks and protective stops remain unimplemented."
    }
