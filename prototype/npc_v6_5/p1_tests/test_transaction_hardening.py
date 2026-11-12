"""P1-02 review regressions through the existing command and journal interfaces."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from npc_training.domain import load_domain
from npc_training.transaction_actions import ACTION_TERMS, CONTRACT, REMEDY_VALID_FOR_S, validate_transaction_action
from npc_training.world_runtime import WorldRuntime
import test_transactions as prior


class ReviewFixture(unittest.TestCase):
    def setUp(self):
        self.flow = prior.TransactionTest()
        self.flow.setUp()
        self.world = self.flow.world

    def action(self, *args, **kwargs):
        return self.flow.action(*args, **kwargs)

    def case(self, ref):
        candidates = self.world.observe("a")["disputes"]
        outcome = next(row["source_event_ref"] for row in self.world.observe("a")["relationship_evidence"]
                       if row["transaction_ref"] == ref)
        return next(row for row in candidates if row["outcome_event_ref"] == outcome)

    def balance(self, who):
        return self.flow.stock(f"wallet.{who}")["quantity"]

    def available(self, who):
        return self.world.observe(who)["available_resources"][f"wallet.{who}"]

    def open_case(self):
        ref = self.flow.launch("trade")
        self.action("a", "transaction.deliberate_breach", ref)
        self.action("b", "transaction.dispute", ref, reason="delivery")
        return ref

    def propose(self, stones=8):
        ref = self.open_case()
        self.action("a", "transaction.compensate", ref, offer_stones=stones)
        return ref

    def payload(self, actor, template, key, ref, version=1, **fields):
        return prior.command(self.world, actor, template, dict(transaction_ref=ref, expected_version=version, **fields), key)

    def verify_rollback(self, actor, payload, fault):
        before, journal = self.world.snapshot(), self.world.events_after()
        actors = {ref: self.world.observe(ref) for ref in before["actors"]}
        with fault, self.assertRaisesRegex(OSError, "injected"):
            self.world.submit(actor, payload)
        self.assertEqual(self.world.snapshot(), before)
        self.assertEqual(self.world.events_after(), journal)
        self.assertEqual({ref: self.world.observe(ref) for ref in before["actors"]}, actors)
        receipt = self.world.submit(actor, payload)
        self.assertEqual(receipt["decision"], "accepted", receipt)
        after = self.world.events_after()
        self.assertEqual(self.world.submit(actor, payload), receipt)
        self.assertEqual(self.world.events_after(), after)
        self.assertGreater(len(after), len(journal))
        self.world.validate_integrity()
        return receipt


class DisputeAndCompensationTest(ReviewFixture):
    def test_r01_formal_schema_and_runtime_reject_bad_fields(self):
        ref = self.propose()
        domain, schema = load_domain()
        common = dict(transaction_ref=ref, expected_version=1)
        valid_terms = {
            "transaction.dispute": dict(common, reason="delivery"),
            "transaction.dispute.reply": dict(common, accept=True),
            "transaction.remedy.reply": dict(common, accept=True, proposal_version=1),
            "transaction.remedy.withdraw": dict(common, proposal_version=1),
        }
        self.assertTrue(set(valid_terms) <= ACTION_TERMS.keys())
        draft_validator = None
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            pass
        else:
            Draft202012Validator.check_schema(CONTRACT)
            draft_validator = Draft202012Validator(CONTRACT)
        before, journal = self.world.snapshot(), self.world.events_after()
        for template, terms in valid_terms.items():
            validate_transaction_action(domain, template, terms, schema)
            if draft_validator:
                draft_validator.validate(terms)
            malformed = [dict(terms, unexpected=1), dict(terms, transaction_ref=[]), dict(terms, expected_version=True)]
            if "reason" in terms:
                malformed.append(dict(terms, reason=[]))
            if "accept" in terms:
                malformed.append(dict(terms, accept="true"))
            if "proposal_version" in terms:
                malformed.append(dict(terms, proposal_version="1"))
            for field in terms:
                missing = dict(terms)
                del missing[field]
                malformed.append(missing)
            for values in [*malformed, None, []]:
                with self.subTest(template=template, values=values):
                    self.flow.send("b", template, values, ok=False)
        self.action("c", "transaction.remedy.reply", ref, accept=True, proposal_version=1, ok=False)
        self.action("b", "transaction.remedy.reply", ref, version=2, accept=True, proposal_version=1, ok=False)
        self.assertEqual(self.world.snapshot(), before)
        self.assertEqual(self.world.events_after(), journal)

    def test_r02_held_funds_allow_only_other_stones_to_move(self):
        ref = self.propose()
        self.assertEqual((self.balance("a"), self.available("a")), (20, 12))
        move = dict(operation="transfer", resource_ref="wallet.a", owner_ref="a", recipient_ref="c", quantity=13)
        self.assertEqual(self.world.change_resources("blocked", [move])["decision"], "rejected")
        self.assertEqual(self.world.change_resources("free", [dict(move, quantity=12)])["decision"], "accepted")
        self.assertEqual(self.available("a"), 0)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1)
        self.assertEqual((self.balance("a"), self.balance("b"), self.balance("c")), (0, 28, 32))

    def test_r02_hold_blocks_new_trade_and_second_compensation(self):
        first = self.propose(15)
        second = self.flow.offer("trade", price_stones=6, start_not_before_s=3)
        self.action("b", "transaction.accept", second, ok=False)
        self.action("b", "transaction.decline", second)
        self.action("b", "transaction.dispute", second, reason="payment")
        self.action("a", "transaction.compensate", second, offer_stones=6, ok=False)
        self.assertEqual(self.available("a"), 5)
        self.action("a", "transaction.remedy.withdraw", first, proposal_version=1)
        self.action("a", "transaction.compensate", second, offer_stones=6)
        self.assertEqual(self.available("a"), 14)

    def test_r02_accept_and_retry_cannot_double_pay(self):
        ref = self.propose()
        payload = self.payload("b", "transaction.remedy.reply", "accept", ref, accept=True, proposal_version=1)
        first = self.world.submit("b", payload)
        self.assertEqual(first["decision"], "accepted", first)
        self.assertEqual(len(first["event_refs"]), 2)
        self.assertEqual(self.world.submit("b", payload), first)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1, ok=False)
        self.assertEqual((self.balance("a"), self.balance("b")), (12, 28))
        self.assertEqual(self.case(ref)["proposal"]["status"], "paid")
        self.world.validate_integrity()

    def test_r02_history_rejects_a_forged_remedy_release_amount(self):
        ref = self.propose()
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1)
        events = self.world.events_after()
        note = events[-1]["data"]["details"]
        note["proposal"]["stones"] = 5
        note["escrow_postings"][0]["quantity_delta"] = 5
        note["escrow_postings"][1]["quantity_delta"] = -5
        with self.assertRaisesRegex(ValueError, "original held proposal"):
            self.world.validate_integrity(self.world.snapshot(), events=events)

    def test_r02_reject_releases_reservation_without_debit(self):
        ref = self.propose()
        self.action("b", "transaction.remedy.reply", ref, accept=False, proposal_version=1)
        self.assertEqual((self.balance("a"), self.available("a")), (20, 20))
        self.assertEqual(self.case(ref)["proposal"]["status"], "rejected")
        self.world.advance(2 + REMEDY_VALID_FOR_S)
        self.assertEqual(self.case(ref)["status"], "unresolved")

    def test_r02_withdraw_releases_and_old_version_cannot_accept_new_hold(self):
        ref = self.propose()
        self.action("b", "transaction.remedy.withdraw", ref, proposal_version=1, ok=False)
        self.action("a", "transaction.remedy.withdraw", ref, proposal_version=1)
        self.assertEqual(self.available("a"), 20)
        self.action("a", "transaction.compensate", ref, offer_stones=3)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1, ok=False)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=2)
        self.assertEqual(self.balance("a"), 17)

    def test_r02_expiry_releases_before_same_second_command(self):
        ref = self.propose()
        expiry = self.case(ref)["proposal"]["expires_at_s"]
        self.world.advance(expiry - 1)
        self.assertEqual(self.available("a"), 12)
        self.world.advance(expiry)
        self.assertEqual(self.available("a"), 20)
        self.assertEqual(self.case(ref)["proposal"]["status"], "expired")
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1, ok=False)
        self.assertEqual(self.world.events_after()[-1]["data"]["operation"], "remedy_expired")


class SettlementFaultTest(ReviewFixture):
    def transfer_fault(self, resource):
        apply = self.world._ledger._transfer
        def inject(stocks, operation, postings):
            apply(stocks, operation, postings)
            if operation["resource_ref"] == resource:
                raise OSError("injected transfer fault")
        return patch.object(self.world._ledger, "_transfer", side_effect=inject)

    def event_fault(self, predicate):
        append = self.world._append
        def inject(record):
            append(record)
            if predicate(record):
                raise OSError("injected event write fault")
        return patch.object(self.world, "_append", side_effect=inject)

    def check_transfer(self, kind, template, actor, resource, **fields):
        ref = self.flow.launch(kind)
        self.verify_rollback(actor, self.payload(actor, template, "resume", ref, **fields),
                             self.transfer_fault(resource))
        self.assertEqual(self.flow.record(ref)["phase"], "settled")

    def test_r04_trade_material_fault(self):
        self.check_transfer("trade", "trade.complete", "a", "herbs")

    def test_r04_trade_price_fault(self):
        self.check_transfer("trade", "trade.complete", "a", "wallet.a")

    def test_r04_commission_delivery_fault(self):
        self.check_transfer("commission", "commission.deliver", "b", "herbs", item_ref="herbs", quantity=4)

    def test_r04_commission_fee_fault(self):
        self.check_transfer("commission", "commission.deliver", "b", "wallet.a", item_ref="herbs", quantity=4)

    def test_r04_borrow_refund_posting_fault(self):
        from npc_training import transactions
        ref = self.flow.launch("borrow")
        def refund(world, record, event):
            result = original(world, record, event)
            if event == "settle" and any(row["bucket"] == "escrow" and row["quantity_delta"] == -6 for row in result[1]):
                raise OSError("injected refund posting fault")
            return result
        original = transactions.plan_postings
        self.verify_rollback("a", self.payload("a", "borrow.return", "resume", ref),
                             patch.object(transactions, "plan_postings", side_effect=refund))
        self.assertEqual(self.available("a"), 20)

    def test_r04_borrow_return_journal_fault(self):
        ref = self.flow.launch("borrow")
        self.verify_rollback("a", self.payload("a", "borrow.return", "resume", ref),
                             self.event_fault(lambda row: row["kind"] == "transaction_transition"))
        self.assertEqual(self.available("a"), 20)

    def ready_cooperation(self):
        ref = self.flow.launch("cooperation")
        self.world.advance(4)
        for actor in ("a", "b"):
            self.world.record_cooperation_progress(actor, ref, 1)
        return ref

    def test_r04_cooperation_booking_release_fault(self):
        from npc_training.transactions import TransactionBook
        ref = self.ready_cooperation()
        original = TransactionBook._sync_cooperation
        def inject(book, world, record):
            result = original(book, world, record)
            if record["phase"] == "settled":
                raise OSError("injected booking release fault")
            return result
        self.verify_rollback("a", self.payload("a", "cooperation.complete", "resume", ref),
                             patch.object(TransactionBook, "_sync_cooperation", inject))

    def test_r04_cooperation_terminal_event_fault(self):
        ref = self.ready_cooperation()
        self.verify_rollback("a", self.payload("a", "cooperation.complete", "resume", ref),
                             self.event_fault(lambda row: row["kind"] == "transaction_transition"))

    def test_r04_compensation_payment_fault(self):
        ref = self.propose()
        self.verify_rollback("b", self.payload("b", "transaction.remedy.reply", "resume", ref,
                             accept=True, proposal_version=1), self.transfer_fault("wallet.a"))
        self.assertEqual(self.balance("b"), 28)

    def test_r04_compensation_payment_event_fault(self):
        ref = self.propose()
        self.verify_rollback("b", self.payload("b", "transaction.remedy.reply", "resume", ref,
                             accept=True, proposal_version=1),
                             self.event_fault(lambda row: row["kind"] == "resource_changed"))
        self.assertEqual(self.balance("b"), 28)

    def test_r04_compensation_dispute_event_fault_after_payment(self):
        ref = self.propose()
        self.verify_rollback("b", self.payload("b", "transaction.remedy.reply", "resume", ref,
                             accept=True, proposal_version=1),
                             self.event_fault(lambda row: row["kind"] == "transaction_note"
                                              and row["data"]["operation"] == "remedy_accepted"))
        self.assertEqual(self.balance("b"), 28)

class BorrowLifecycleTest(ReviewFixture):
    def test_r03_offer_identifies_furnace_and_payer(self):
        ref = self.flow.offer("borrow")
        record = self.flow.record(ref)
        self.assertEqual(record["phase"], "offered")
        self.assertEqual(record["roles"], {"borrower": "a", "lender": "b"})
        self.assertEqual(record["terms"]["item_ref"], "furnace")

    def test_r03_lender_decline_creates_no_hold(self):
        ref = self.flow.offer("borrow")
        self.action("b", "transaction.decline", ref)
        record = self.flow.record(ref)
        self.assertEqual(record["outcome_cause"], "refused")
        self.assertEqual(record["reservations"], [])

    def test_r03_lender_counteroffer_changes_signed_terms(self):
        ref = self.flow.offer("borrow")
        self.action("b", "transaction.counter", ref, kind="borrow",
                    revised_terms=dict(prior.OFFER["borrow"], return_within_s=8),
                    offer_valid_for_s=9, start_not_before_s=3, start_before_s=10)
        record = self.flow.record(ref)
        self.assertEqual(record["terms"]["return_within_s"], 8)
        self.assertEqual(record["signatures"][0]["actor_ref"], "b")
        self.assertEqual(record["terms_version"], 2)

    def test_r03_both_counter_deposit_and_deadline_then_sign_same_version(self):
        ref = self.flow.offer("borrow")
        for actor, version, deposit, duration in (("b", 1, 9, 7), ("a", 2, 4, 8)):
            self.action(actor, "transaction.counter", ref, version=version, kind="borrow",
                        revised_terms=dict(prior.OFFER["borrow"], deposit_stones=deposit, return_within_s=duration),
                        offer_valid_for_s=9, start_not_before_s=2, start_before_s=10)
        self.action("b", "transaction.accept", ref, version=2, ok=False)
        self.action("b", "transaction.accept", ref, version=3)
        record = self.flow.record(ref)
        self.assertEqual(record["fulfillment_due_at_s"], 10)
        self.assertEqual(self.available("a"), 16)
        self.assertEqual({row["terms_version"] for row in record["signatures"]}, {3})

    def test_r03_confirmation_reserves_furnace_but_does_not_grant_early_access(self):
        ref = self.flow.offer("borrow")
        self.action("b", "transaction.accept", ref)
        reservation = next(row for row in self.flow.record(ref)["reservations"] if row["kind"] == "furnace")
        self.assertEqual((reservation["start_s"], reservation["until_s"], reservation["status"]), (2, 7, "held"))
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))

    def test_r03_confirmed_cancel_releases_furnace_and_deposit(self):
        ref = self.flow.offer("borrow")
        self.action("b", "transaction.accept", ref)
        self.action("a", "transaction.cancel", ref)
        record = self.flow.record(ref)
        self.assertTrue(all(x["status"] == "released" for x in record["reservations"]))
        self.assertEqual(self.available("a"), 20)
        second = self.flow.offer("borrow", actor="c")
        self.action("b", "transaction.accept", second)

    def test_r03_started_access_ends_at_return(self):
        ref = self.flow.launch("borrow")
        self.assertTrue(self.world.has_furnace_access("a", "furnace"))
        self.action("a", "borrow.return", ref)
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))

    def test_r03_return_releases_exact_deposit_and_duplicate_does_not_refund_again(self):
        ref = self.flow.launch("borrow")
        self.assertEqual(self.available("a"), 14)
        payload = self.payload("a", "borrow.return", "return", ref)
        receipt = self.world.submit("a", payload)
        self.assertEqual(receipt["decision"], "accepted")
        self.assertEqual(self.available("a"), 20)
        event = self.world.events_after()[-1]
        deltas = event["data"]["event"]["resource_deltas"]
        self.assertEqual({(row["bucket"], row["quantity_delta"]) for row in deltas},
                         {("use_right", -1), ("escrow", -6), ("owned", 6)})
        self.assertEqual(self.world.submit("a", payload), receipt)
        self.action("a", "borrow.return", ref, ok=False)
        self.assertEqual(self.world.events_after()[-1], event)

    def test_r03_timeout_releases_held_assets_and_disables_access(self):
        ref = self.flow.launch("borrow")
        self.world.advance(7)
        record = self.flow.record(ref)
        self.assertEqual(record["outcome_cause"], "fulfillment_expired")
        self.assertEqual(self.available("a"), 20)
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))
        self.assertTrue(all(row["status"] == "released" for row in record["reservations"]))

    def test_r03_lifespan_interrupt_records_no_fault_without_blame(self):
        resources = self.world.snapshot()["world"]["resources"]
        people = [dict(actor_ref=who, site_ref="hall", age_s=1, remaining_lifespan_s=life)
                  for who, life in (("a", 4), ("b", 12), ("c", 12))]
        self.world = self.flow.world = WorldRuntime(actors=people, sites=["hall"], resources=resources)
        ref = self.flow.launch("borrow")
        self.world.advance(4)
        record = self.flow.record(ref)
        self.assertEqual((record["outcome_cause"], self.available("a")), ("no_fault", 20))
        self.assertIsNone(self.world.observe("b")["relationship_evidence"][0]["relationship_signal"])

    def test_r03_confirmation_fail_then_same_command_recovers(self):
        ref = self.flow.offer("borrow")
        payload = self.payload("b", "transaction.accept", "resume-confirm", ref)
        self.verify_rollback("b", payload, patch.object(self.world, "_append", side_effect=OSError("injected confirm")))
        self.assertEqual(self.flow.record(ref)["phase"], "confirmed")
        self.assertEqual(self.available("a"), 14)


class CooperationScopeTest(ReviewFixture):
    def test_r05_share_is_signed_metadata_and_work_only_experiment(self):
        observations = []
        for share in (0.0, 1.0):
            self.flow.setUp()
            self.world = self.flow.world
            ref = self.flow.offer("cooperation", lead_share=share)
            self.action("b", "transaction.accept", ref)
            self.world.advance(2)
            self.action("a", "transaction.start", ref)
            baseline = self.world.snapshot()["world"]["resources"]
            self.world.advance(4)
            self.world.record_cooperation_progress("a", ref, 1)
            self.action("a", "cooperation.complete", ref, ok=False)
            self.world.record_cooperation_progress("b", ref, 1)
            self.action("a", "cooperation.complete", ref)
            record = self.flow.record(ref)
            self.assertEqual(record["terms"]["lead_share"], share)
            self.assertEqual(self.world.snapshot()["world"]["resources"], baseline)
            observations.append(self.world.observe("a")["cooperation_scope"])
        self.assertEqual(observations, [CONTRACT["x-npc-cooperation"]] * 2)
        self.assertFalse(observations[0]["lead_share_allocation"])
        self.assertFalse(observations[0]["world_target_evaluation"])
        self.assertIn("does not allocate", CONTRACT["$defs"]["cooperation_terms_experiment"]["properties"]["lead_share"]["description"])

class DisputeHistoryTest(ReviewFixture):
    def notes(self):
        events = self.world.events_after()
        return events, [row for row in events if row["kind"] == "transaction_note"]

    def verify_bad_history(self, snapshot, events, message):
        before = self.world.snapshot(), self.world.events_after()
        with self.assertRaisesRegex(ValueError, message):
            self.world.validate_integrity(snapshot, events=events)
        self.assertEqual((self.world.snapshot(), self.world.events_after()), before)

    def close_case(self):
        ref = self.open_case()
        self.action("a", "transaction.dispute.reply", ref, accept=True)
        return ref

    def test_r07_01_forged_opening_actor_rejected(self):
        self.open_case()
        state = self.world.snapshot()
        events, notes = self.notes()
        note = notes[0]
        note["data"]["actor_ref"] = "a"
        state["transaction_state"]["dispute_commands"][note["event_ref"]]["command"]["action"]["actor_ref"] = "a"
        self.verify_bad_history(state, events, "opener")

    def test_r07_02_forged_dispute_source_rejected_even_if_payload_id_changes(self):
        self.open_case()
        state = self.world.snapshot()
        events, notes = self.notes()
        notes[0]["source"]["ref"] = "forged"
        self.verify_bad_history(state, events, "note authority")
        notes[0]["data"]["command_id"] = "forged"
        self.verify_bad_history(state, events, "matching accepted command")

    def test_r07_03_forged_closing_actor_rejected(self):
        self.close_case()
        state = self.world.snapshot()
        events, notes = self.notes()
        close = notes[-1]
        close["data"]["actor_ref"] = "b"
        state["transaction_state"]["dispute_commands"][close["event_ref"]]["command"]["action"]["actor_ref"] = "b"
        self.verify_bad_history(state, events, "other party")

    def test_r07_04_opener_cannot_close_own_dispute(self):
        ref = self.open_case()
        before = self.world.snapshot(), self.world.events_after()
        self.action("b", "transaction.dispute.reply", ref, accept=False, ok=False)
        self.assertEqual((self.world.snapshot(), self.world.events_after()), before)

    def test_r07_05_dispute_cannot_close_with_held_compensation(self):
        ref = self.propose()
        before = self.world.snapshot(), self.world.events_after()
        self.action("a", "transaction.dispute.reply", ref, accept=True, ok=False)
        self.assertEqual((self.world.snapshot(), self.world.events_after()), before)
        state = self.world.snapshot()
        events, notes = self.notes()
        forged = deepcopy(notes[-1])
        seq = len(events) + 1
        forged.update(sequence=seq, event_ref=f"event.{seq}", source={"kind":"actor_command", "ref":"forged"})
        forged["resource_refs"] = []
        forged["data"].update(command_id="forged", operation="dispute_closed")
        forged["data"]["details"].update(status="resolved", escrow_postings=[])
        state["world"].update(last_event_sequence=seq, revision=state["world"]["revision"] + 1)
        state["transaction_state"]["dispute_commands"][forged["event_ref"]] = self.forged_binding(
            forged, "transaction.dispute.reply", accept=True)
        self.verify_bad_history(state, [*events, forged], "held compensation")

    @staticmethod
    def forged_binding(event, template, **fields):
        data = event["data"]
        return dict(command=dict(command_id=data["command_id"], action=dict(actor_ref=data["actor_ref"],
                    template=template, terms=dict(transaction_ref=data["transaction_ref"],
                    expected_version=data["terms_version"], **fields))),
                    receipt=dict(command_id=data["command_id"], decision="accepted", at_s=event["at_s"],
                    transaction_ref=data["transaction_ref"], transaction_version=data["terms_version"],
                    event_refs=[event["event_ref"]]))

    def test_r07_06_duplicate_opening_rejected_in_commands_and_history(self):
        ref = self.open_case()
        self.action("a", "transaction.dispute", ref, reason="other", ok=False)
        state = self.world.snapshot()
        events, notes = self.notes()
        forged = deepcopy(notes[0])
        seq = len(events) + 1
        forged.update(sequence=seq, event_ref=f"event.{seq}", source={"kind":"actor_command", "ref":"second"})
        forged["data"]["command_id"] = "second"
        state["world"].update(last_event_sequence=seq, revision=state["world"]["revision"] + 1)
        state["transaction_state"]["dispute_commands"][forged["event_ref"]] = self.forged_binding(
            forged, "transaction.dispute", reason="delivery")
        self.verify_bad_history(state, [*events, forged], "duplicate dispute")

    def test_r07_07_skipped_opening_and_stale_snapshot_rejected(self):
        ref = self.close_case()
        state = self.world.snapshot()
        events, notes = self.notes()
        opened, closed = notes
        events.remove(opened)
        state["world"]["last_event_sequence"] -= 1
        state["world"]["revision"] -= 1
        bindings = state["transaction_state"]["dispute_commands"]
        skipped = bindings.pop(closed["event_ref"])
        closed.update(event_ref=opened["event_ref"], sequence=opened["sequence"])
        skipped["receipt"]["event_refs"] = [closed["event_ref"]]
        bindings[closed["event_ref"]] = skipped
        self.verify_bad_history(state, events, "open predecessor")
        state = self.world.snapshot()
        state["transaction_state"]["disputes"][ref]["status"] = "open"
        self.verify_bad_history(state, self.world.events_after(), "complete event history")

    def test_r07_08_normal_close_withdraw_and_accepted_payment_replay(self):
        self.close_case()
        self.world.validate_integrity(self.world.snapshot(), events=self.world.events_after())
        self.flow.setUp()
        self.world = self.flow.world
        ref = self.propose()
        self.action("a", "transaction.remedy.withdraw", ref, proposal_version=1)
        self.action("a", "transaction.dispute.reply", ref, accept=False)
        self.world.validate_integrity(self.world.snapshot(), events=self.world.events_after())
        self.flow.setUp()
        self.world = self.flow.world
        ref = self.propose()
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1)
        self.world.validate_integrity(self.world.snapshot(), events=self.world.events_after())


class TerminationRefundTest(ReviewFixture):
    def check_refund(self, kind, ending, expected):
        if ending == "death":
            resources = self.world.snapshot()["world"]["resources"]
            people = [dict(actor_ref=who, site_ref="hall", age_s=1, remaining_lifespan_s=life)
                      for who, life in (("a", 12), ("b", 4), ("c", 12))]
            self.world = self.flow.world = WorldRuntime(actors=people, sites=["hall"], resources=resources)
        initial = self.world.snapshot()["world"]["resources"]
        ref = self.flow.offer(kind)
        self.action("b", "transaction.accept", ref)
        self.assertEqual(self.available("a"), 14)
        if kind == "trade":
            self.assertEqual(self.world.observe("b")["available_resources"]["herbs"], 6)
        canceled = ending.startswith("cancel")
        if ending not in {"missed", "cancel_confirmed"}:
            self.world.advance(2)
            self.action("a", "transaction.start", ref)
        if canceled:
            cancel = self.payload("a", "transaction.cancel", "terminate", ref)
            result = self.world.submit("a", cancel)
            self.assertEqual(result["decision"], "accepted")
            already = self.world.events_after()
            self.assertEqual(self.world.submit("a", cancel), result)
            self.assertEqual(self.world.events_after(), already)
        else:
            self.world.advance({"missed": 3, "late": 7, "death": 4}[ending])
        record = self.flow.record(ref)
        self.assertEqual((record["phase"], record["outcome_cause"]),
                         ("canceled" if canceled else "failed", expected))
        self.assertTrue(all(row["status"] == "released" for row in record["reservations"]))
        self.assertEqual(self.world.snapshot()["world"]["resources"], initial)
        self.assertEqual(self.available("a"), 20)
        self.assertEqual(self.world.observe("b")["available_resources"]["herbs"], 10)
        terminal = [row["data"] for row in self.world.events_after() if row["kind"] == "transaction_transition"
                    and row["data"]["transaction"]["phase"] in {"canceled","failed","settled"}]
        self.assertEqual(len(terminal), 1)
        self.assertEqual(terminal[0]["transaction"], record)
        deltas = {tuple(row[k] for k in ("resource_ref","bucket","quantity_delta"))
                  for row in terminal[0]["event"]["resource_deltas"]}
        required = {("wallet.a","escrow",-6), ("wallet.a","owned",6)}
        if kind == "trade":
            required.update({("herbs","reserved",-4), ("herbs","owned",4)})
        self.assertEqual(deltas, required)
        before = self.world.events_after()
        self.action("a", "transaction.cancel", ref, ok=False)
        self.world.advance(self.world.time_status()["at_s"])
        self.assertEqual(self.world.events_after(), before)

    def test_r08_trade_start_missed(self):
        self.check_refund("trade", "missed", "start_missed")

    def test_r08_trade_fulfillment_expired(self):
        self.check_refund("trade", "late", "fulfillment_expired")

    def test_r08_trade_lifespan_interrupt(self):
        self.check_refund("trade", "death", "no_fault")

    def test_r08_trade_cancel_and_repeated_refund_command(self):
        for phase in ("cancel_confirmed", "cancel"):
            with self.subTest(phase=phase):
                self.flow.setUp()
                self.world = self.flow.world
                self.check_refund("trade", phase, "withdrawn")

    def test_r08_commission_start_missed(self):
        self.check_refund("commission", "missed", "start_missed")

    def test_r08_commission_fulfillment_expired(self):
        self.check_refund("commission", "late", "fulfillment_expired")

    def test_r08_commission_lifespan_interrupt(self):
        self.check_refund("commission", "death", "no_fault")

    def test_r08_commission_cancel_and_repeated_refund_command(self):
        for phase in ("cancel_confirmed", "cancel"):
            with self.subTest(phase=phase):
                self.flow.setUp()
                self.world = self.flow.world
                self.check_refund("commission", phase, "withdrawn")


class WithdrawSchemaTest(ReviewFixture):
    def test_r09_formal_withdraw_schema_and_empty_or_invalid_versions(self):
        ref = self.propose()
        domain, schema = load_domain()
        template = "transaction.remedy.withdraw"
        terms = dict(transaction_ref=ref, expected_version=1, proposal_version=1)
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            validator = None
        else:
            validator = Draft202012Validator(ACTION_TERMS[template])
        if validator:
            validator.validate(terms)
        validate_transaction_action(domain, template, terms, schema)
        prior_state, prior_events = self.world.snapshot(), self.world.events_after()
        for changes in ({"transaction_ref":""}, {"transaction_ref":"   "}, {"expected_version":0},
                        {"proposal_version":-1}, {"proposal_version":True}, {"proposal_version":2**63},
                        {"proposal_version":1.5}, {"extra":False}):
            malformed = dict(terms, **changes)
            with self.subTest(malformed=malformed):
                if validator:
                    self.assertFalse(validator.is_valid(malformed))
                with self.assertRaises(ValueError):
                    validate_transaction_action(domain, template, malformed, schema)
                self.flow.send("a", template, malformed, ok=False)
        self.assertEqual((self.world.snapshot(), self.world.events_after()), (prior_state, prior_events))
        self.assertEqual(self.available("a"), 12)
        self.action("a", template, ref, proposal_version=1)
        self.assertEqual(self.available("a"), 20)
        self.action("a", "transaction.compensate", ref, offer_stones=2)
        self.assertEqual(self.case(ref)["proposal"]["proposal_version"], 2)

class PositiveCompensationTest(ReviewFixture):
    def test_r10_zero_negative_and_nonintegers_leave_world_untouched(self):
        ref = self.open_case()
        before = self.world.snapshot(), self.world.events_after()
        for amount in (0, -1, 1.5, 1.0, True, "1"):
            with self.subTest(amount=amount):
                result = self.action("a", "transaction.compensate", ref, offer_stones=amount, ok=False)
                self.assertEqual(result["event_refs"], [])
                self.assertEqual((self.world.snapshot(), self.world.events_after()), before)
                self.assertEqual((self.balance("a"), self.balance("b"), self.available("a")), (20, 20, 20))
                self.assertIsNone(self.case(ref)["proposal"])

    def test_r10_minimum_compensation_has_actual_payment_event_and_retry_is_idempotent(self):
        ref = self.propose(1)
        self.assertEqual(self.available("a"), 19)
        command = self.payload("b", "transaction.remedy.reply", "minimum-payment", ref, accept=True, proposal_version=1)
        receipt = self.world.submit("b", command)
        self.assertEqual(receipt["decision"], "accepted")
        self.assertEqual(self.world.submit("b", command), receipt)
        self.assertEqual((self.balance("a"), self.balance("b")), (19, 21))
        case = self.case(ref)
        self.assertEqual(case["proposal"]["status"], "paid")
        payment, note = self.world.events_after()[-2:]
        self.assertEqual(receipt["event_refs"], [case["payment_event_ref"], note["event_ref"]])
        self.assertEqual(payment["kind"], "resource_changed")
        self.assertEqual([(row["resource_ref"], row["quantity_delta"]) for row in payment["data"]["postings"]],
                         [("wallet.a", -1), ("wallet.b", 1)])
        self.world.validate_integrity()

    def test_r10_forged_zero_paid_history_and_missing_payment_are_rejected(self):
        ref = self.propose(1)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1)
        snapshot, events = self.world.snapshot(), self.world.events_after()
        forged = deepcopy(events)
        forged[-1]["data"]["details"]["proposal"]["stones"] = 0
        forged[-1]["data"]["details"]["escrow_postings"] = []
        with self.assertRaises(ValueError):
            self.world.validate_integrity(snapshot, events=forged)
        forged = deepcopy(snapshot)
        forged["transaction_state"]["disputes"][ref]["proposal"]["stones"] = 0
        with self.assertRaises(ValueError):
            self.world.validate_integrity(forged, events=events)
        forged = deepcopy(events)
        del forged[-1]["data"]["details"]["payment_event_ref"]
        with self.assertRaisesRegex(ValueError, "bind a payment event"):
            self.world.validate_integrity(snapshot, events=forged)

    def test_r10_schema_and_replay_validate_positive_amount_including_alternatives(self):
        from npc_training.replays import validate_replay_input
        domain, schema = load_domain()
        ref = self.flow.offer("borrow")
        self.action("b", "transaction.decline", ref)
        snapshot = self.world.snapshot()["world"]
        replay = dict(case_id="r10", actors={"a": {}, "b": {}, "c": {}}, state=dict(
            resources={row["resource_ref"]: row for row in snapshot["resources"]},
            transactions={ref:self.flow.record(ref)}),
            steps=[dict(action="transaction.compensate", actor_ref="a",
                        terms=dict(transaction_ref=ref, expected_version=1, offer_stones=1))])
        self.assertEqual(schema["$defs"]["terms_remedy"]["properties"]["offer_stones"]["minimum"], 1)
        self.assertEqual(ACTION_TERMS["transaction.compensate"]["properties"]["offer_stones"]["minimum"], 1)
        validate_replay_input(domain, replay)
        for amount in (0, -1, 1.0, 1.5):
            with self.subTest(amount=amount):
                invalid = deepcopy(replay)
                invalid["steps"][0]["terms"]["offer_stones"] = amount
                with self.assertRaises(ValueError):
                    validate_replay_input(domain, invalid)
        replay["steps"][0]["alternatives"] = [dict(replay["steps"][0]["terms"], offer_stones=0)]
        with self.assertRaises(ValueError):
            validate_replay_input(domain, replay)
