"""Simulated execution failure drills; real Coinbase trading stays disabled."""
import unittest
from copy import deepcopy

from execution_failure_drill import evolve, plan, simulated_order_gate


CID="elms-test-order-001"


def event(kind, **fields):
    return {"kind":kind,"client_id":CID,**fields}


def acknowledged(qty=3):
    state=evolve(plan(CID,"BUY",qty),event("SIMULATE_SEND"))
    return evolve(state,event("ACK",exchange_id="paper-exchange-01"))


class ExecutionFailureDrillTests(unittest.TestCase):
    def test_new_order_is_never_real_trade_authorized(self):
        initial=plan(CID,"BUY",3)
        self.assertEqual(initial["status"],"DRAFT")
        self.assertFalse(simulated_order_gate(initial)["may_submit_real_order"])
        self.assertFalse(simulated_order_gate(initial)["may_auto_retry"])
        self.assertIs(initial["trade_authorized"],False)

    def test_uncertain_submission_blocks_ack_and_retry(self):
        state=evolve(plan(CID,"SELL",2),event("SIMULATE_SEND"))
        unknown=evolve(state,event("SUBMISSION_UNCERTAIN"))
        self.assertTrue(simulated_order_gate(unknown)["unresolved_submission"])
        for kind in ("SIMULATE_SEND","ACK","FILL","REJECT","CANCEL_CONFIRMED"):
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                evolve(unknown,event(kind,exchange_id="X",contracts=1,
                                     fill_id="f1",authoritative=True))
        self.assertEqual(unknown["status"],"UNKNOWN_SUBMISSION")

    def test_not_found_after_uncertain_submission_does_not_resubmit(self):
        uncertain=evolve(evolve(plan(CID,"BUY",1),event("SIMULATE_SEND")),
                         event("SUBMISSION_UNCERTAIN"))
        next_state=evolve(uncertain,event("RECONCILE",exchange_status="NOT_FOUND",
                                         authoritative=True))
        self.assertEqual(next_state["status"],"UNKNOWN_SUBMISSION")
        self.assertFalse(simulated_order_gate(next_state)["may_auto_retry"])

    def test_authoritative_accepted_recovery(self):
        uncertain=evolve(evolve(plan(CID,"BUY",2),event("SIMULATE_SEND")),
                         event("SUBMISSION_UNCERTAIN"))
        recovered=evolve(uncertain,event("RECONCILE",authoritative=True,
                                         exchange_status="ACCEPTED",
                                         exchange_id="verified-001"))
        self.assertEqual(recovered["status"],"ACKNOWLEDGED")
        self.assertEqual(recovered["exchange_id"],"verified-001")
        self.assertFalse(simulated_order_gate(recovered)["may_submit_real_order"])

    def test_reconcile_without_authoritative_confirmation_rejected(self):
        uncertain=evolve(evolve(plan(CID,"BUY",1),event("SIMULATE_SEND")),
                         event("SUBMISSION_UNCERTAIN"))
        with self.assertRaisesRegex(ValueError,"authoritative"):
            evolve(uncertain,event("RECONCILE",exchange_status="REJECTED"))

    def test_partial_fills_and_exact_terminal_quantity(self):
        state=acknowledged()
        state=evolve(state,event("FILL",fill_id="f1",contracts=1))
        self.assertEqual(state["status"],"PARTIAL_FILL")
        self.assertEqual(state["filled_contracts"],1)
        state=evolve(state,event("FILL",fill_id="f2",contracts=2))
        self.assertEqual(state["status"],"FILLED")
        self.assertEqual(state["filled_contracts"],3)
        with self.assertRaisesRegex(ValueError,"Terminal"):
            evolve(state,event("FILL",fill_id="f3",contracts=1))

    def test_duplicate_fill_does_not_increase_qty(self):
        state=evolve(acknowledged(),event("FILL",fill_id="f1",contracts=1))
        before=deepcopy(state)
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            evolve(state,event("FILL",fill_id="f1",contracts=1))
        self.assertEqual(state,before)

    def test_overfill_is_rejected(self):
        state=acknowledged(2)
        with self.assertRaisesRegex(ValueError,"overfilling"):
            evolve(state,event("FILL",fill_id="f1",contracts=3))

    def test_pending_cancel_not_confirmed(self):
        state=acknowledged()
        with self.assertRaisesRegex(ValueError,"authoritative"):
            evolve(state,event("CANCEL_CONFIRMED"))
        confirmed=evolve(state,event("CANCEL_CONFIRMED",authoritative=True))
        self.assertEqual(confirmed["status"],"CANCELED")
        self.assertEqual(confirmed["filled_contracts"],0)

    def test_canceled_after_partial_does_not_erase_existing_fill(self):
        state=evolve(acknowledged(),event("FILL",fill_id="f1",contracts=1))
        state=evolve(state,event("CANCEL_CONFIRMED",authoritative=True))
        self.assertEqual(state["status"],"CANCELED")
        self.assertEqual(state["filled_contracts"],1)

    def test_conflicting_order_reference_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            evolve(acknowledged(),event("ACK",exchange_id="another-exchange-order"))

    def test_cross_order_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"Client ID mismatch"):
            evolve(acknowledged(),{"kind":"FILL","client_id":"wrong",
                                   "fill_id":"f1","contracts":1})

    def test_invalid_quantity_and_client_id_rejected(self):
        for quantity in (0,-1,True,1.5):
            with self.subTest(quantity=quantity),self.assertRaises(ValueError):
                plan(CID,"BUY",quantity)
        with self.assertRaises(ValueError):
            plan("x","BUY",1)

    def test_malformed_untrusted_state_cannot_grant_authorization(self):
        state=acknowledged()
        state["trade_authorized"]=True
        with self.assertRaisesRegex(ValueError,"Live or malformed"):
            evolve(state,event("FILL",fill_id="f1",contracts=1))

    def test_input_not_mutated_by_transition(self):
        initial=plan(CID,"BUY",1)
        prior=deepcopy(initial)
        next_state=evolve(initial,event("SIMULATE_SEND"))
        self.assertEqual(initial,prior)
        self.assertEqual(next_state["events_applied"],1)

    def test_module_has_no_broker_order_api(self):
        import execution_failure_drill
        self.assertFalse(hasattr(execution_failure_drill,"RESTClient"))
        self.assertFalse(hasattr(execution_failure_drill,"create_order"))
        self.assertFalse(hasattr(execution_failure_drill,"Coinbase"))

if __name__=="__main__":
    unittest.main()
