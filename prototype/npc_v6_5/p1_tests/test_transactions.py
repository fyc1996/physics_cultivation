"""P1-02 lifecycles exercised through the WorldRuntime command and scheduler boundary."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from npc_training.world_runtime import WorldRuntime


def scenario():
    actors = [dict(actor_ref=ref, site_ref="hall", age_s=100, remaining_lifespan_s=90) for ref in ("a","b","c")]
    assets = [dict(resource_ref=f"wallet.{ref}", owner_ref=ref, kind="spirit_stones", quantity=20, site_ref=None)
              for ref in ("a","b","c")]
    assets.extend((
        dict(resource_ref="herbs", owner_ref="b", kind="cultivation_material", quantity=10, site_ref="hall"),
        dict(resource_ref="furnace", owner_ref="b", kind="furnace", quantity=1, site_ref="hall"),
    ))
    return WorldRuntime(actors=actors, sites=["hall"], resources=assets, cooperation_goals={"joint": 2})


def command(world, actor, template, terms, key):
    view = world.observe(actor)
    return dict(command_id=key, expected_world_revision=None, action=dict(action_id=key, actor_ref=actor,
                observation_ref=view["observation_ref"], observed_at_s=view["at_s"], template=template, terms=terms))


OFFER = {
    "borrow": dict(item_ref="furnace", deposit_stones=6, return_within_s=5),
    "trade": dict(item_ref="herbs", quantity=4, price_stones=6, exchange_within_s=5),
    "commission": dict(item_ref="herbs", quantity=4, fee_stones=6, deliver_within_s=5),
    "cooperation": dict(goal_ref="joint", activity_s=5, lead_share=.6),
}


class TransactionTest(TestCase):
    def setUp(self):
        self.world = scenario()
        self.serial = 0

    def send(self, actor, template, terms, *, ok=True):
        self.serial += 1
        receipt = self.world.submit(actor, command(self.world, actor, template, terms, f"cmd.{self.serial}"))
        self.assertEqual(receipt["decision"], "accepted" if ok else "rejected", receipt)
        return receipt

    def offer(self, kind, actor="a", counter="b", **patches):
        terms = dict(OFFER[kind], counterparty_ref=counter, start_not_before_s=2, start_before_s=10,
                     offer_valid_for_s=10)
        return self.send(actor, f"{kind}.offer", dict(terms, **patches))["transaction_ref"]

    def action(self, actor, template, ref, version=1, *, ok=True, **fields):
        return self.send(actor, template, dict(transaction_ref=ref, expected_version=version, **fields), ok=ok)

    def record(self, ref):
        return next(row for row in self.world.snapshot()["world"]["transactions"] if row["transaction_ref"] == ref)

    def stock(self, ref):
        return next(row for row in self.world.snapshot()["world"]["resources"] if row["resource_ref"] == ref)

    def launch(self, kind):
        ref = self.offer(kind)
        self.action("b", "transaction.accept", ref)
        self.world.advance(2)
        self.action("a", "transaction.start", ref)
        return ref

    def test_trade_signed_version_and_atomic_settlement(self):
        ref = self.offer("trade")
        self.action("b", "transaction.counter", ref, kind="trade", revised_terms=dict(OFFER["trade"], price_stones=7),
                    start_not_before_s=2, start_before_s=10, offer_valid_for_s=10)
        self.action("a", "transaction.accept", ref, ok=False)
        self.action("b", "transaction.accept", ref, 2, ok=False)
        self.action("a", "transaction.accept", ref, 2)
        signed = self.record(ref)
        self.assertEqual(signed["terms_version"], 2)
        self.assertEqual({row["actor_ref"] for row in signed["signatures"]}, {"a", "b"})
        self.assertEqual(self.world.observe("a")["available_resources"]["wallet.a"], 13)
        self.assertEqual(self.world.observe("b")["available_resources"]["herbs"], 6)
        rejected = self.world.change_resources("over-reserved", [dict(operation="transfer", resource_ref="wallet.a",
                                                owner_ref="a", recipient_ref="c", quantity=14)])
        self.assertEqual(rejected["decision"], "rejected")
        self.action("a", "transaction.start", ref, 2, ok=False)
        self.world.advance(2)
        self.action("b", "transaction.start", ref, 2)
        self.action("b", "trade.complete", ref, 2, ok=False)
        self.action("a", "trade.complete", ref, 2)
        self.assertEqual((self.stock("wallet.a")["quantity"], self.stock("wallet.b")["quantity"]), (13, 27))
        self.assertEqual(self.stock(f"{ref}.delivery")["owner_ref"], "a")
        self.assertEqual(self.stock("herbs")["quantity"], 6)
        self.assertEqual(self.world.resource_totals()["cultivation_material"], 10)
        self.assertEqual(self.world.observe("b")["relationship_evidence"][0]["relationship_signal"], "fulfilled")
        self.assertNotIn("transactions", self.world.observe("c"))

    def test_borrow_exclusive_access_return_and_refund(self):
        ref = self.offer("borrow")
        other = self.offer("borrow", actor="c")
        self.action("b", "transaction.accept", ref)
        self.action("b", "transaction.accept", other, ok=False)
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))
        self.world.advance(2)
        self.action("a", "transaction.start", ref)
        self.assertTrue(self.world.has_furnace_access("a", "furnace"))
        self.assertFalse(self.world.has_furnace_access("c", "furnace"))
        self.action("a", "borrow.return", ref)
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))
        self.assertEqual(self.stock("wallet.a")["quantity"], 20)
        self.assertEqual(self.stock("furnace")["owner_ref"], "b")
        self.assertTrue(all(row["status"] == "released" for row in self.record(ref)["reservations"]))

    def test_commission_rejects_wrong_delivery_and_settles_once(self):
        ref = self.launch("commission")
        self.action("b", "commission.deliver", ref, item_ref="herbs", quantity=3, ok=False)
        self.action("a", "commission.deliver", ref, item_ref="herbs", quantity=4, ok=False)
        payload = command(self.world, "b", "commission.deliver", dict(transaction_ref=ref, expected_version=1,
                          item_ref="herbs", quantity=4), "once")
        receipt = self.world.submit("b", payload)
        self.assertEqual(receipt["decision"], "accepted")
        self.assertEqual(self.world.submit("b", payload), receipt)
        self.action("b", "commission.deliver", ref, item_ref="herbs", quantity=4, ok=False)
        self.assertEqual(self.stock("wallet.b")["quantity"], 26)
        self.assertEqual(self.record(ref)["phase"], "settled")

    def test_cooperation_bilateral_work_goal_and_automatic_due_completion(self):
        ref = self.launch("cooperation")
        self.action("a", "cooperation.complete", ref, ok=False)
        self.world.advance(4)
        a = self.world.record_cooperation_progress("a", ref, 1)
        self.assertEqual(self.world.record_cooperation_progress("a", ref, 1), a)
        self.action("a", "cooperation.complete", ref, ok=False)
        self.world.record_cooperation_progress("b", ref, 1)
        self.world.advance(7)
        self.assertEqual(self.record(ref)["phase"], "settled")
        end = self.world.snapshot()["world"]["activities"][0]
        self.assertEqual((end["phase"], end["actual_end_s"]), ("completed", 7))
        self.assertEqual(len(self.world.observe("a")["relationship_evidence"]), 1)

    def test_cooperation_unfulfilled_duration_releases_both(self):
        ref = self.launch("cooperation")
        self.world.advance(7)
        self.assertEqual(self.record(ref)["outcome_cause"], "fulfillment_expired")
        self.assertEqual({row["status"] for row in self.world.snapshot()["world"]["person_reservations"]}, {"released"})

    def test_decline_withdraw_start_missed_offer_and_fulfillment_expiry(self):
        rejected = self.offer("trade")
        self.action("a", "transaction.decline", rejected, ok=False)
        self.action("b", "transaction.decline", rejected)
        withdrawn = self.offer("borrow")
        self.action("b", "transaction.cancel", withdrawn, ok=False)
        self.action("a", "transaction.cancel", withdrawn)
        missed = self.offer("borrow")
        self.action("b", "transaction.accept", missed)
        self.world.advance(3)
        self.assertEqual(self.record(missed)["outcome_cause"], "start_missed")
        offered = self.offer("commission")
        self.world.advance(13)
        self.assertEqual(self.record(offered)["outcome_cause"], "offer_expired")
        due = self.offer("borrow", start_not_before_s=14, start_before_s=20)
        self.action("b", "transaction.accept", due)
        self.world.advance(14)
        self.action("a", "transaction.start", due)
        self.world.advance(19)
        self.assertEqual(self.record(due)["outcome_cause"], "fulfillment_expired")
        self.assertEqual(self.stock("wallet.a")["quantity"], 20)

    def test_breach_dispute_and_bilateral_compensation(self):
        ref = self.launch("trade")
        self.action("a", "transaction.deliberate_breach", ref)
        self.assertEqual(self.world.observe("b")["relationship_evidence"][0]["relationship_signal"], "peer_breach")
        self.action("b", "transaction.dispute", ref, reason="delivery")
        self.action("c", "transaction.dispute.reply", ref, accept=True, ok=False)
        self.action("a", "transaction.compensate", ref, offer_stones=2)
        self.action("a", "transaction.remedy.reply", ref, accept=True, proposal_version=1, ok=False)
        self.action("b", "transaction.remedy.reply", ref, accept=True, proposal_version=1)
        self.assertEqual(self.stock("wallet.b")["quantity"], 22)
        self.assertEqual(self.record(ref)["outcome_cause"], "deliberate_breach")
        self.assertEqual(self.world.observe("b")["disputes"][0]["status"], "resolved")

    def test_confirm_event_failure_rolls_back_holds_and_revision(self):
        ref = self.offer("trade")
        original = self.world.snapshot()
        payload = command(self.world, "b", "transaction.accept", dict(transaction_ref=ref, expected_version=1), "retry")
        with patch.object(self.world, "_append", side_effect=OSError("journal failure")):
            with self.assertRaisesRegex(OSError, "journal failure"):
                self.world.submit("b", payload)
        self.assertEqual(self.world.snapshot(), original)
        self.assertEqual(self.world.submit("b", payload)["decision"], "accepted")

    def test_concurrent_confirmation_of_same_lot_cannot_overbook(self):
        from concurrent.futures import ThreadPoolExecutor
        first = self.offer("trade", quantity=8)
        second = self.offer("trade", actor="c", quantity=8)
        commands = [command(self.world, "b", "transaction.accept", dict(transaction_ref=ref, expected_version=1),
                            f"race.{ref}") for ref in (first, second)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts = list(pool.map(lambda cmd: self.world.submit("b", cmd), commands))
        self.assertEqual(sum(row["decision"] == "accepted" for row in receipts), 1)
        self.assertEqual(self.world.observe("b")["available_resources"]["herbs"], 2)
        loser = next(ref for ref in (first, second) if self.record(ref)["phase"] == "offered")
        retry = self.action("b", "transaction.accept", loser, ok=False)
        self.assertEqual(retry["reason"], "insufficient_unreserved_stock")

    def test_cooperation_booking_blocks_other_activity_and_consent_is_versioned(self):
        ref = self.offer("cooperation")
        self.action("b", "transaction.accept", ref)
        self.send("a", "cultivation.practice", {"activity_s": 3}, ok=False)
        self.world.advance(2)
        self.action("a", "transaction.start", ref)
        with self.assertRaisesRegex(ValueError, "stale_transaction_version"):
            self.world.record_cooperation_progress("a", ref, 0)
        self.action("b", "transaction.cancel", ref)
        self.assertEqual(self.record(ref)["phase"], "canceled")
        self.send("a", "cultivation.practice", {"activity_s": 3})

    def test_settlement_and_dispute_observations_are_party_local_and_journal_bound(self):
        ref = self.launch("trade")
        self.action("a", "trade.complete", ref)
        snapshot, events = self.world.snapshot(), self.world.events_after()
        self.world.validate_integrity(snapshot, events=events)
        for party in ("a", "b"):
            outcomes = [row for row in self.world.observe(party)["transaction_observations"]
                        if row["kind"] == "transaction_result"]
            self.assertEqual(len(outcomes), 1)
            self.assertTrue(outcomes[0]["experience_eligible"])
            self.assertEqual(outcomes[0]["payload"]["subject_ref"], ref)
        self.assertNotIn("transaction_observations", self.world.observe("c"))
        forged = deepcopy(snapshot)
        forged["transaction_state"]["outcomes"][ref]["a"]["source_event_ref"] = "event.1"
        with self.assertRaisesRegex(ValueError, "observed authoritative outcome"):
            self.world.validate_integrity(forged, events=events)

    def test_no_fault_interruption_refunds_live_contract_on_death(self):
        assets = self.world.snapshot()["world"]["resources"]
        actors = [dict(actor_ref=ref, site_ref="hall", age_s=1, remaining_lifespan_s=life)
                  for ref, life in (("a", 12), ("b", 4), ("c", 12))]
        self.world = WorldRuntime(actors=actors, sites=["hall"], resources=assets)
        ref = self.launch("borrow")
        self.world.advance(4)
        self.assertEqual(self.record(ref)["outcome_cause"], "no_fault")
        self.assertEqual(self.world.observe("a")["available_resources"]["wallet.a"], 20)
        self.assertFalse(self.world.has_furnace_access("a", "furnace"))

    def test_unregistered_party_and_item_are_rejected_without_an_offer(self):
        self.send("a", "trade.offer", dict(OFFER["trade"], counterparty_ref="unregistered",
                  start_not_before_s=2, start_before_s=10, offer_valid_for_s=10), ok=False)
        self.send("a", "borrow.offer", dict(OFFER["borrow"], item_ref="missing", counterparty_ref="b",
                  start_not_before_s=2, start_before_s=10, offer_valid_for_s=10), ok=False)
        self.assertEqual(self.world.snapshot()["world"]["transactions"], [])
