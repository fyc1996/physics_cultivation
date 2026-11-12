from copy import deepcopy
import unittest

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None

from npc_training.domain import load_domain
from npc_training.world_semantics import (validate_transaction, validate_transition, validate_person_time,
    personal_observations, transaction_deadlines, validate_world_event, validate_world_state,
    candidate_harm_inputs, validate_command_transition, furnace_use_effective)


class SemanticContractTest(unittest.TestCase):
    def setUp(self):
        self.domain, _ = load_domain()

    def settled(self, at_s):
        loan = self.transaction()
        return dict(loan,phase="settled",started_at_s=25,terminal_at_s=at_s,outcome_cause="completed",
                    reservations=[dict(loan["reservations"][0],status="released")])

    def transaction(self):
        return dict(transaction_ref="loan.a", kind="borrow", linked_transaction_ref=None,
            phase="confirmed", terms_version=1, roles={"borrower":"a","lender":"b"},
            offer_author_ref="a", signatures=[
                dict(actor_ref="a", terms_version=1, signed_at_s=10),
                dict(actor_ref="b", terms_version=1, signed_at_s=15)],
            created_at_s=10, offer_issued_at_s=10, offer_expires_at_s=20,
            start_not_before_s=22, start_before_s=30, confirmed_at_s=15,
            scheduled_start_at_s=25, started_at_s=None, fulfillment_due_at_s=45, terminal_at_s=None,
            terms=dict(item_ref="f1",return_within_s=20,deposit_stones=0), outcome_cause=None,
            reservations=[dict(reservation_ref="r1",controller_ref="a",resource_ref="f1",
                kind="furnace",quantity=1,reserved_at_s=15,start_s=25,until_s=45,status="held")])

    def settled_with_escrow(self):
        record = self.settled(30)
        record["terms"]["deposit_stones"] = 5
        record["reservations"].append(dict(reservation_ref="deposit", controller_ref="a",
            resource_ref="wallet.a", kind="spirit_stones", quantity=5, reserved_at_s=15,
            start_s=15, until_s=None, status="released"))
        return record

    def test_offer_start_and_fulfillment_are_independent(self):
        record = self.transaction()
        validate_transaction(self.domain, record)
        self.assertEqual(transaction_deadlines(self.domain, record), {"offer_expires_at_s": 20,
            "start_missed_at_s": 26, "fulfillment_due_at_s": 45})
        record["fulfillment_due_at_s"] = 35
        with self.assertRaisesRegex(ValueError, "fulfillment"):
            validate_transaction(self.domain, record)

    def test_signatures_roles_and_terminal_reason_are_cross_checked(self):
        record = self.transaction()
        for patch in ({"roles":{"borrower":"a","lender":"a"}},
                      {"phase":"settled","terminal_at_s":45,"outcome_cause":"no_fault"},
                      {"signatures":[dict(actor_ref="b", terms_version=2,signed_at_s=15)]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_transaction(self.domain, dict(record, **patch))

    def test_escrow_retains_borrower_payment_role(self):
        record = self.transaction()
        record["terms"]["deposit_stones"] = 5
        record["reservations"].append(dict(reservation_ref="deposit",controller_ref="a",
            resource_ref="wallet.a",kind="spirit_stones",quantity=5,reserved_at_s=15,start_s=15,until_s=None,status="held"))
        validate_transaction(self.domain,record)
        record["reservations"][1]["controller_ref"] = "b"
        with self.assertRaisesRegex(ValueError, "paying role"):
            validate_transaction(self.domain,record)

    def test_reg_01_cooperation_cannot_reserve_unrelated_furnace(self):
        loan = self.transaction()
        extra = dict(loan["reservations"][0], controller_ref="a")
        record = dict(loan, kind="cooperation", roles={"lead":"a","partner":"b"},
                      terms=dict(goal_ref="g1", activity_s=20, lead_share=.6), reservations=[extra])
        with self.assertRaisesRegex(ValueError, "resource kind"):
            validate_transaction(self.domain,record)
        validate_transaction(self.domain, dict(record, reservations=[]))

    def test_reg_02_escrow_cannot_first_bind_at_start(self):
        record = self.transaction()
        record["terms"]["deposit_stones"] = 5
        record["reservations"].append(dict(reservation_ref="deposit",controller_ref="a",resource_ref="wallet.a",
            kind="spirit_stones",quantity=5,reserved_at_s=15,start_s=25,until_s=None,status="held"))
        with self.assertRaisesRegex(ValueError, "effective at confirmation"):
            validate_transaction(self.domain,record)
        record["reservations"][-1]["start_s"] = 15
        validate_transaction(self.domain, record)

    def test_reserved_furnace_only_becomes_usable_during_actual_execution(self):
        record = self.transaction()
        validate_transaction(self.domain,record)
        self.assertFalse(furnace_use_effective(record,"a","f1",25))
        running = dict(record,phase="executing",started_at_s=25)
        validate_transition(self.domain, record, running, "start", "transaction.start", 25, actor_ref="a")
        self.assertFalse(furnace_use_effective(running,"a","f1",24))
        self.assertFalse(furnace_use_effective(running,"b","f1",25))
        self.assertTrue(furnace_use_effective(running,"a","f1",25))
        self.assertTrue(furnace_use_effective(running,"a","f1",44))
        self.assertFalse(furnace_use_effective(running,"a","f1",45))

    @unittest.skipUnless(Draft202012Validator, "Draft 2020-12 check needs the development jsonschema library")
    def test_resource_reservation_schema(self):
        _, schema = load_domain()
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator({"$ref": "#/$defs/transaction", "$defs": schema["$defs"]})
        loan = self.transaction()
        validator.validate(loan)
        cooperation = dict(loan, kind="cooperation", roles={"lead": "a", "partner": "b"},
                           terms={"goal_ref": "g1", "activity_s": 20, "lead_share": .6})
        self.assertFalse(validator.is_valid(cooperation))
        validator.validate(dict(cooperation, reservations=[]))
        missing = deepcopy(loan)
        del missing["reservations"][0]["reserved_at_s"]
        self.assertFalse(validator.is_valid(missing))

    def test_f09_terminal_escrow_matches_signed_amount_role_and_account(self):
        record = self.settled_with_escrow()
        validate_transaction(self.domain, record)
        furnace, deposit = record["reservations"]
        for fields in ({"quantity": 4}, {"controller_ref": "b"}):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "escrow"):
                validate_transaction(self.domain, dict(record, reservations=[furnace, dict(deposit, **fields)]))
        state = dict(at_s=30, actor_refs=["a", "b"], transactions=[record], person_reservations=[], activities=[],
                     resources=[dict(resource_ref="f1", kind="furnace", owner_ref="b", quantity=1),
                                dict(resource_ref="wallet.a", kind="spirit_stones", owner_ref="a", quantity=0),
                                dict(resource_ref="wallet.b", kind="spirit_stones", owner_ref="b", quantity=0)])
        validate_world_state(self.domain, state)
        deposit["resource_ref"] = "wallet.b"
        with self.assertRaisesRegex(ValueError, "escrow.*account"):
            validate_world_state(self.domain, state)

    def test_f09_terminal_furnace_matches_signed_resource_and_role(self):
        record = self.settled(30)
        validate_transaction(self.domain, record)
        for fields in ({"resource_ref": "another.furnace"}, {"controller_ref": "b"}):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "furnace"):
                reservation = dict(record["reservations"][0], **fields)
                validate_transaction(self.domain, dict(record, reservations=[reservation]))

    def test_f09_confirmed_terminal_reservations_cannot_be_lost(self):
        for record in (self.settled_with_escrow(),
                       dict(self.settled_with_escrow(), phase="canceled", started_at_s=None,
                            terminal_at_s=16, outcome_cause="withdrawn"),
                       dict(self.settled_with_escrow(), phase="failed", started_at_s=None,
                            terminal_at_s=26, outcome_cause="start_missed")):
            validate_transaction(self.domain, record)
            furnace, deposit = record["reservations"]
            for remainder in ([furnace], [deposit], []):
                with self.subTest(phase=record["phase"], remaining=len(remainder)), self.assertRaises(ValueError):
                    validate_transaction(self.domain, dict(record, reservations=remainder))
        unconfirmed = self.transaction()
        unconfirmed.update(phase="canceled", reservations=[], signatures=unconfirmed["signatures"][:1],
                           terminal_at_s=14, outcome_cause="withdrawn", confirmed_at_s=None,
                           scheduled_start_at_s=None, fulfillment_due_at_s=None)
        validate_transaction(self.domain, unconfirmed)

    def test_f09_terminal_trade_keeps_the_sellers_signed_lot_after_transfer(self):
        _, escrow = self.settled_with_escrow()["reservations"]
        material = dict(escrow, reservation_ref="material", resource_ref="lot.b", kind="cultivation_material",
                        controller_ref="b", quantity=3, status="consumed")
        record = dict(self.settled(30), kind="trade", roles={"buyer": "a", "seller": "b"},
                      terms=dict(item_ref="lot.b", quantity=3, price_stones=5, exchange_within_s=20),
                      reservations=[dict(escrow, status="consumed"), material])
        state = dict(at_s=30, actor_refs=["a", "b"], transactions=[record], person_reservations=[], activities=[],
                     resources=[dict(resource_ref="lot.b", kind="cultivation_material", owner_ref="a", quantity=3),
                                dict(resource_ref="wallet.a", kind="spirit_stones", owner_ref="a", quantity=0)])
        validate_world_state(self.domain, state)
        for fields in ({"resource_ref": "another.lot"}, {"quantity": 2}, {"controller_ref": "a"}):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "seller's signed lot"):
                validate_transaction(self.domain, dict(record, reservations=[escrow, dict(material, **fields)]))

    def test_f09_terminal_commission_keeps_the_clients_signed_fee(self):
        _, escrow = self.settled_with_escrow()["reservations"]
        record = dict(self.settled(30), kind="commission", roles={"client": "a", "contractor": "b"},
                      terms=dict(item_ref="result", quantity=1, fee_stones=5, deliver_within_s=20),
                      reservations=[dict(escrow, status="consumed")])
        validate_transaction(self.domain, record)
        with self.assertRaisesRegex(ValueError, "escrow"):
            validate_transaction(self.domain, dict(record, reservations=[]))

    def test_bound_start_and_late_nonfulfillment(self):
        before = self.transaction()
        running = dict(before, phase="executing", started_at_s=25)
        validate_transition(self.domain, before, running, "start", "transaction.start", 25, actor_ref="a")
        with self.assertRaises(ValueError):
            validate_transition(self.domain, before, running, "start", "transaction.cancel", 25, actor_ref="a")
        with self.assertRaises(ValueError):
            validate_transition(self.domain, before, running, "start", "transaction.start", 26, actor_ref="a")
        failed = dict(running, phase="failed", terminal_at_s=45, outcome_cause="fulfillment_expired",
                      reservations=[dict(before["reservations"][0],status="released")])
        validate_transition(self.domain, running, failed, "expire", None, 45)
        with self.assertRaises(ValueError):
            validate_transition(self.domain, running, dict(failed,outcome_cause="deliberate_breach"),
                                "expire", None, 45)
        settled = dict(failed,phase="settled",outcome_cause="completed")
        validate_transition(self.domain,running,settled,"complete_due",None,45)
        with self.assertRaisesRegex(ValueError, "open fulfillment"):
            validate_transition(self.domain,running,settled,"settle","borrow.return",45,actor_ref="a")
        with self.assertRaisesRegex(ValueError, "kind"):
            validate_transition(self.domain,running,dict(settled,terminal_at_s=40),
                                "settle","trade.complete",40,actor_ref="a")

    def test_counter_preserves_roles_and_replaces_signatures(self):
        sample = self.transaction()
        before = dict(sample, phase="offered", signatures=sample["signatures"][:1],reservations=[],
                      confirmed_at_s=None,scheduled_start_at_s=None,fulfillment_due_at_s=None)
        after = dict(before, phase="negotiating", terms_version=2, offer_author_ref="b",
                     offer_issued_at_s=15,offer_expires_at_s=23,
                     signatures=[dict(actor_ref="b",terms_version=2,signed_at_s=15)])
        validate_transition(self.domain,before,after,"counter","transaction.counter",15,actor_ref="b")
        with self.assertRaisesRegex(ValueError, "authorized"):
            validate_transition(self.domain,before,after,"counter","transaction.counter",15,actor_ref="a")
        with self.assertRaisesRegex(ValueError, "role"):
            validate_transition(self.domain,before,dict(after,roles={"borrower":"b","lender":"a"}),
                                "counter","transaction.counter",15,actor_ref="b")
        action = dict(template="transaction.counter",actor_ref="b",observed_at_s=14,
            terms=dict(transaction_ref="loan.a",expected_version=1,kind="borrow",revised_terms=after["terms"],
                       offer_valid_for_s=8,start_not_before_s=22,start_before_s=30))
        validate_command_transition(self.domain,action,before,after,15)
        action["terms"]["expected_version"] = 2
        with self.assertRaisesRegex(ValueError, "current transaction version"):
            validate_command_transition(self.domain,action,before,after,15)
        action["terms"]["expected_version"] = 1
        action["terms"]["offer_valid_for_s"] = 9
        with self.assertRaisesRegex(ValueError, "signed terms and timing"):
            validate_command_transition(self.domain,action,before,after,15)

    def test_actor_time_conflict_and_early_release(self):
        first = dict(reservation_ref="r1",actor_ref="a",activity_ref="w1",transaction_ref=None,
                     start_s=10,end_s=30,status="held",released_at_s=None,reserved_at_s=2)
        second = dict(first,reservation_ref="r2",activity_ref="w2",start_s=20,end_s=40)
        def activity(row):
            return dict(activity_ref=row["activity_ref"],kind="practice",transaction_ref=None,
                created_at_s=1,time_reservation_refs=[row["reservation_ref"]],phase="scheduled",actual_start_s=None,
                actual_end_s=None,outcome_cause=None)
        with self.assertRaisesRegex(ValueError, "conflict"):
            validate_person_time([first,second],[activity(first),activity(second)])
        released=dict(first,status="released",released_at_s=19)
        canceled=dict(activity(first),phase="canceled",actual_end_s=19,outcome_cause="withdrawn")
        validate_person_time([released,second],[canceled,activity(second)])
        with self.assertRaisesRegex(ValueError, "time release"):
            validate_person_time([dict(released,released_at_s=1),second],
                                 [dict(canceled,actual_end_s=1),activity(second)])

    def test_observation_payload_is_recipient_bound_and_causal(self):
        stocks, entries = self.loan_closing_ledger()
        transaction = self.settled_with_escrow()
        context = dict(transaction=transaction, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        event = dict(event_ref="e1",sequence=1,at_s=30,effect="atomic_settle",command_id="c1",
            transaction_ref="loan.a",actor_ref="a",action_template="borrow.return",
            transaction_event=dict(event="settle",before_phase="executing",after_phase="settled",outcome_cause="completed"),
            resource_deltas=entries,
            consequences=[],disclosures=[dict(recipient_ref="b",observed_at_s=32,kind="claim",
                payload=dict(subject_ref="a",claim_key="returned",claim_value=True))])
        validate_world_event(self.domain,event,**context)
        self.assertEqual(personal_observations(self.domain,event,"b",31,**context),[])
        self.assertEqual(personal_observations(self.domain,event,"c",99,**context),[])
        observed,=personal_observations(self.domain,event,"b",32,**context)
        self.assertNotIn("resource_deltas",observed)
        self.assertFalse(observed["experience_eligible"])
        forged=deepcopy(event)
        forged["disclosures"][0]["observed_at_s"]=19
        with self.assertRaises(ValueError):
            validate_world_event(self.domain,forged,**context)
        wrong_account=deepcopy(event)
        wrong_account["disclosures"][0].update(kind="own_resource_delta",
            payload=dict(resource_ref="wallet.a",kind="spirit_stones",bucket="owned",quantity_delta=5))
        with self.assertRaisesRegex(ValueError, "another actor"):
            validate_world_event(self.domain,wrong_account,**context)

    def test_snapshot_rejects_overlapping_furnace_rights(self):
        first = self.transaction()
        second = dict(first, transaction_ref="loan.b",
                      reservations=[dict(first["reservations"][0], reservation_ref="r2")])
        state = dict(at_s=16,actor_refs=["a","b"],transactions=[first],person_reservations=[],activities=[],
                     resources=[dict(resource_ref="f1",kind="furnace",owner_ref="b",quantity=1)])
        validate_world_state(self.domain,state)
        with self.assertRaisesRegex(ValueError, "furnace rights conflict"):
            validate_world_state(self.domain,dict(state,transactions=[first,second]))

    def cooperation(self):
        loan = self.transaction()
        tx = dict(loan, kind="cooperation",roles={"lead":"a","partner":"b"},reservations=[],
                  phase="executing", started_at_s=25,
                  terms=dict(goal_ref="g1",activity_s=20,lead_share=.6))
        activity = dict(activity_ref="w",kind="cooperation",transaction_ref="loan.a",created_at_s=10,
            time_reservation_refs=["a1","b1"],phase="running",actual_start_s=25,actual_end_s=None,outcome_cause=None)
        reservations = [dict(reservation_ref=actor+"1",actor_ref=actor,activity_ref="w",transaction_ref="loan.a",
                             reserved_at_s=15,start_s=25,end_s=45,status="running",released_at_s=None)
                        for actor in ("a","b")]
        return dict(at_s=25,actor_refs=["a","b"],transactions=[tx],resources=[],
                    person_reservations=reservations,activities=[activity])

    def test_cooperation_activity_and_transaction_phase_agree(self):
        state = self.cooperation()
        validate_world_state(self.domain,state)
        state["transactions"][0].update(phase="confirmed", started_at_s=None)
        with self.assertRaisesRegex(ValueError,"execution phases"):
            validate_world_state(self.domain,state)

    def test_f10_cooperation_bookings_must_match_confirmation_tick(self):
        for reserved_at_s in (14, 16):
            state = self.cooperation()
            state["person_reservations"][0]["reserved_at_s"] = reserved_at_s
            with self.subTest(reserved_at_s=reserved_at_s), self.assertRaisesRegex(ValueError, "confirmation"):
                validate_world_state(self.domain, state)

    def test_f11_cooperation_activity_kind_must_match_transaction(self):
        state = self.cooperation()
        state["activities"][0]["kind"] = "research"
        with self.assertRaisesRegex(ValueError, "activity kind"):
            validate_world_state(self.domain, state)

    def test_f10_f11_terminal_cooperation_retains_original_booking(self):
        state = self.cooperation()
        state["at_s"] = 30
        state["transactions"][0].update(phase="settled", terminal_at_s=30, outcome_cause="completed")
        state["activities"][0].update(phase="completed", actual_end_s=30, outcome_cause="completed")
        for row in state["person_reservations"]:
            row.update(status="completed", released_at_s=30)
        validate_world_state(self.domain, state)
        with self.assertRaisesRegex(ValueError, "person-time reservations"):
            validate_world_state(self.domain, dict(state, person_reservations=[], activities=[]))
        incorrect = deepcopy(state)
        incorrect["activities"][0]["kind"] = "research"
        with self.assertRaisesRegex(ValueError, "activity kind"):
            validate_world_state(self.domain, incorrect)
        state["person_reservations"][0]["reserved_at_s"] = 16
        with self.assertRaisesRegex(ValueError, "confirmation"):
            validate_world_state(self.domain, state)

    def test_bound_impact_requires_known_nonparticipant(self):
        action = dict(actor_ref="a",third_party_impact=dict(affected_nonparticipant_refs=["c"],severity=.2))
        self.assertEqual(candidate_harm_inputs(action,participant_refs={"a","b"},visible_actor_refs={"b","c"}),
                         {"transferred_harm":.2})
        with self.assertRaisesRegex(ValueError, "known nonparticipants"):
            candidate_harm_inputs(action,participant_refs={"a","c"},visible_actor_refs={"c"})
        with self.assertRaisesRegex(ValueError, "known nonparticipants"):
            candidate_harm_inputs(action,participant_refs={"a","b"},visible_actor_refs={"b"})

    def test_only_actor_observed_terminal_outcome_is_experience(self):
        stocks = [self.stock("f1", "b", 1, "furnace")]
        context = dict(transaction=self.settled(30), resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        event = dict(event_ref="e2",sequence=2,at_s=30,effect="atomic_settle",command_id="c2",
            transaction_ref="loan.a",actor_ref="a",action_template="borrow.return",
            transaction_event=dict(event="settle",before_phase="executing",after_phase="settled",outcome_cause="completed"),
            resource_deltas=[self.posting("f1", "a", "furnace", "use_right", -1)],
            consequences=[],disclosures=[dict(recipient_ref="b",observed_at_s=31,
                kind="transaction_result",payload=dict(subject_ref="loan.a",phase="settled",cause="completed",
                firsthand=True))])
        self.assertFalse(personal_observations(self.domain,event,"b",30,**context))
        observed, = personal_observations(self.domain,event,"b",31,**context)
        self.assertTrue(observed["experience_eligible"])
        for patch in ({"actor_ref":"intruder"},{"command_id":None},{"action_template":"trade.complete"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                personal_observations(self.domain,dict(event,**patch),"b",31,**context)
        event["disclosures"][0]["payload"]["firsthand"] = False
        observed, = personal_observations(self.domain,event,"b",31,**context)
        self.assertFalse(observed["experience_eligible"])
        event["disclosures"][0]["recipient_ref"] = "c"
        with self.assertRaisesRegex(ValueError, "participant"):
            personal_observations(self.domain,event,"c",31,**context)

    def test_activity_observation_rejects_unbooked_actor_even_when_event_names_them(self):
        activity = dict(activity_ref="w1",kind="practice",transaction_ref=None,created_at_s=1,
            time_reservation_refs=["r1"],phase="completed",actual_start_s=10,actual_end_s=30,outcome_cause="completed")
        reservation = dict(reservation_ref="r1",actor_ref="a",activity_ref="w1",transaction_ref=None,
            reserved_at_s=2,start_s=10,end_s=30,status="completed",released_at_s=30)
        event = dict(event_ref="e3",sequence=3,at_s=30,effect="activity_ended",activity_ref="w1",command_id=None,
            action_template=None,transaction_ref=None,actor_ref="a",transaction_event=None,
            consequences=[],resource_deltas=[],disclosures=[dict(recipient_ref="a",observed_at_s=30,
            kind="activity_result",payload=dict(subject_ref="w1",phase="completed",cause="completed",firsthand=True))])
        observed, = personal_observations(self.domain,event,"a",30,activity=activity,activity_reservations=[reservation])
        self.assertTrue(observed["experience_eligible"])
        duplicate, = personal_observations(self.domain,dict(event,event_ref="duplicate"),"a",30,
                                            activity=activity,activity_reservations=[reservation])
        self.assertEqual(observed["experience_ref"],duplicate["experience_ref"])
        with self.assertRaisesRegex(ValueError, "actual end"):
            personal_observations(self.domain,dict(event,effect="append_receipt"),"a",30,
                                  activity=activity,activity_reservations=[reservation])
        event["actor_ref"] = event["disclosures"][0]["recipient_ref"] = "c"
        with self.assertRaisesRegex(ValueError, "booked participant"):
            personal_observations(self.domain,event,"c",30,activity=activity,activity_reservations=[reservation])

    def test_persisted_terminal_state_cannot_jump_past_deadline(self):
        ended = dict(self.settled(45),phase="failed",terminal_at_s=46,outcome_cause="unattributed")
        with self.assertRaisesRegex(ValueError, "deadline window"):
            validate_transaction(self.domain,ended)

    def authority_event(self, effect, **fields):
        return dict({"event_ref": "event.1", "sequence": 1, "at_s": 30, "effect": effect,
                     "command_id": None, "action_template": None, "actor_ref": None,
                     "transaction_ref": None, "transaction_event": None, "activity_ref": None,
                     "resource_deltas": [], "consequences": [], "disclosures": []}, **fields)

    def transaction_event(self, transaction, effect, name, *, before="executing", **fields):
        return self.authority_event(effect, transaction_ref=transaction["transaction_ref"],
            at_s=transaction["terminal_at_s"], transaction_event=dict(event=name,
                before_phase=before, after_phase=transaction["phase"], outcome_cause=transaction["outcome_cause"]),
            **fields)

    def test_f14_nontransaction_events_bind_registered_template_and_command(self):
        accepted = self.authority_event("schedule_work", action_template="cultivation.practice",
                                       actor_ref="a", command_id="command.1")
        validate_world_event(self.domain, accepted)
        for fields in ({"effect": "atomic_settle"}, {"action_template": "unknown"},
                       {"command_id": None}, {"actor_ref": None}, {"action_template": "trade.complete"},
                       {"resource_deltas": [dict(resource_ref="lot.a", account_ref="a",
                                                 kind="cultivation_material", bucket="owned", quantity_delta=-1)]},
                       {"effect": "record_offer", "action_template": None, "command_id": None, "actor_ref": None}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(accepted, **fields))

    def test_f14_transaction_event_effect_must_match_its_exact_template(self):
        record = self.settled(30)
        stocks = [self.stock("f1", "b", 1, "furnace")]
        event = self.transaction_event(record, "atomic_settle", "settle", action_template="borrow.return",
                                       actor_ref="a", command_id="command.1",
                                       resource_deltas=[self.posting("f1", "a", "furnace", "use_right", -1)])
        context = dict(transaction=record, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        validate_world_event(self.domain, event, **context)
        with self.assertRaises(ValueError):
            validate_world_event(self.domain, dict(event, effect="release_remaining"), **context)

    def test_f15_ordinary_held_activity_expires_after_start_tick(self):
        state = self.cooperation()
        state.update(at_s=24, transactions=[], person_reservations=state["person_reservations"][:1])
        activity = state["activities"][0]
        activity.update(kind="practice", transaction_ref=None, phase="scheduled", actual_start_s=None,
                        time_reservation_refs=["a1"])
        reservation = state["person_reservations"][0]
        reservation.update(transaction_ref=None, status="held")
        validate_world_state(self.domain, state)
        state["at_s"] = 25
        validate_world_state(self.domain, state)
        state["at_s"] = 26
        with self.assertRaisesRegex(ValueError, "missed.*start"):
            validate_world_state(self.domain, state)
        activity.update(phase="failed", actual_end_s=26, outcome_cause="start_missed")
        reservation.update(status="released", released_at_s=26)
        validate_world_state(self.domain, state)
        for failed_at in (25, 27):
            activity["actual_end_s"] = reservation["released_at_s"] = state["at_s"] = failed_at
            with self.subTest(failed_at=failed_at), self.assertRaisesRegex(ValueError, "missed.*start"):
                validate_world_state(self.domain, state)

    def test_f16_aborted_transactions_release_all_held_resources(self):
        for phase, cause, at_s, started in (("canceled", "withdrawn", 30, 25),
                ("failed", "start_missed", 26, None), ("failed", "fulfillment_expired", 45, 25),
                ("failed", "no_fault", 30, 25), ("failed", "deliberate_breach", 30, 25)):
            record = self.settled_with_escrow()
            record.update(phase=phase, outcome_cause=cause, terminal_at_s=at_s, started_at_s=started)
            validate_transaction(self.domain, record)
            for index in (0, 1):
                forged = deepcopy(record)
                forged["reservations"][index]["status"] = "consumed"
                with self.subTest(cause=cause, index=index), self.assertRaisesRegex(ValueError, "disposition"):
                    validate_transaction(self.domain, forged)

    def test_f16_failure_event_cannot_remove_owned_assets(self):
        record = self.settled_with_escrow()
        record.update(phase="failed", outcome_cause="no_fault")
        stocks, entries = self.loan_closing_ledger()
        context = dict(transaction=record, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        event = self.transaction_event(record, "release_remaining", "fail", resource_deltas=entries)
        validate_world_event(self.domain, event, **context)
        facility, release, refund = entries
        for fields in ({"bucket": "owned"}, {"quantity_delta": -6}, {"quantity_delta": 5},
                       {"resource_ref": "wallet.b"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate_world_event(self.domain,
                    dict(event, resource_deltas=[facility, dict(release, **fields), refund]), **context)

    def completed_cooperation(self, at_s=30):
        state = self.cooperation()
        state["at_s"] = at_s
        state["transactions"][0].update(phase="settled", terminal_at_s=at_s, outcome_cause="completed")
        state["activities"][0].update(phase="completed", actual_end_s=at_s, outcome_cause="completed")
        for row in state["person_reservations"]:
            row.update(status="completed", released_at_s=at_s)
        return state

    def test_f17_shared_activity_result_is_delivered_independently(self):
        state = self.completed_cooperation()
        payload = dict(subject_ref="w", phase="completed", cause="completed", firsthand=True)
        disclosures = [dict(recipient_ref=actor, observed_at_s=at, kind="activity_result", payload=payload.copy())
                       for actor, at in (("a", 30), ("b", 32))]
        event = self.authority_event("activity_ended", activity_ref="w", disclosures=disclosures)
        context = dict(transaction=state["transactions"][0], activity=state["activities"][0],
                       activity_reservations=state["person_reservations"])
        first, = personal_observations(self.domain, event, "a", 30, **context)
        self.assertEqual(personal_observations(self.domain, event, "b", 31, **context), [])
        second, = personal_observations(self.domain, event, "b", 32, **context)
        self.assertTrue(first["experience_eligible"] and second["experience_eligible"])
        self.assertNotEqual(first["experience_ref"], second["experience_ref"])
        self.assertEqual(personal_observations(self.domain, event, "c", 32, **context), [])
        for extra in (dict(disclosures[0], recipient_ref="c"),
                      dict(disclosures[0], payload=dict(payload, firsthand=False))):
            with self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(event, disclosures=[*disclosures, extra]), **context)
        wrong_kind = dict(context, activity=dict(context["activity"], kind="research"))
        with self.assertRaisesRegex(ValueError, "activity kind"):
            validate_world_event(self.domain, event, **wrong_kind)

    def test_f18_cooperation_early_or_due_success_requires_completed_activity(self):
        for at_s, name, fields in ((30, "settle", {"action_template": "cooperation.complete",
                                                "command_id": "command.1", "actor_ref": "a"}),
                                   (45, "complete_due", {})):
            state = self.completed_cooperation(at_s)
            transaction, = state["transactions"]
            activity, = state["activities"]
            reservations = state["person_reservations"]
            event = self.transaction_event(transaction, "atomic_settle", name, **fields)
            validate_world_state(self.domain, state)
            validate_world_event(self.domain, event, transaction=transaction,
                                 activity=activity, activity_reservations=reservations)
            activity.update(phase="failed", outcome_cause="no_fault")
            for row in reservations:
                row["status"] = "released"
            with self.assertRaisesRegex(ValueError, "cooperation.*outcome"):
                validate_world_state(self.domain, state)
            with self.assertRaisesRegex(ValueError, "cooperation.*outcome"):
                validate_world_event(self.domain, event, transaction=transaction,
                                     activity=activity, activity_reservations=reservations)
            transaction.update(phase="failed", outcome_cause="no_fault")
            validate_world_state(self.domain, state)
            failure = self.transaction_event(transaction, "release_remaining", "fail")
            validate_world_event(self.domain, failure, transaction=transaction,
                                 activity=activity, activity_reservations=reservations)

    def stock(self, ref, owner, quantity, kind):
        return dict(resource_ref=ref, owner_ref=owner, quantity=quantity, kind=kind,
                    site_ref="site" if kind == "furnace" else None)

    def posting(self, ref, account, kind, bucket, amount):
        return dict(resource_ref=ref, account_ref=account, kind=kind, bucket=bucket, quantity_delta=amount)

    def loan_closing_ledger(self):
        stocks = [self.stock("f1", "b", 1, "furnace"),
                  self.stock("wallet.a", "a", 20, "spirit_stones")]
        postings = [self.posting("f1", "a", "furnace", "use_right", -1),
                    self.posting("wallet.a", "a", "spirit_stones", "escrow", -5),
                    self.posting("wallet.a", "a", "spirit_stones", "owned", 5)]
        return stocks, postings

    def test_f21_failure_refund_requires_both_sides_and_the_full_facility_release(self):
        record = dict(self.settled_with_escrow(), phase="failed", outcome_cause="no_fault")
        stocks, entries = self.loan_closing_ledger()
        event = self.transaction_event(record, "release_remaining", "fail", resource_deltas=entries)
        context = dict(transaction=record, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        validate_world_event(self.domain, event, **context)
        for invalid in ([], entries[:-1], entries[1:],
                        [*entries[:-1], dict(entries[-1], account_ref="b")],
                        [*entries[:-1], dict(entries[-1], quantity_delta=6)]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(event, resource_deltas=invalid), **context)
        with self.assertRaises(ValueError):
            validate_world_event(self.domain, event, transaction=record)

    def test_f21_confirmation_funds_the_refundable_hold(self):
        record = self.settled_with_escrow()
        record.update(phase="confirmed", started_at_s=None, terminal_at_s=None, outcome_cause=None)
        for hold in record["reservations"]:
            hold["status"] = "held"
        stocks, entries = self.loan_closing_ledger()
        opening = [dict(row, quantity_delta=-row["quantity_delta"]) for row in entries]
        event = self.authority_event("atomic_reserve", at_s=15, transaction_ref="loan.a",
            transaction_event=dict(event="confirm", before_phase="offered", after_phase="confirmed", outcome_cause=None),
            command_id="c1", action_template="transaction.accept", actor_ref="b", resource_deltas=opening)
        validate_world_event(self.domain, event, transaction=record, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        with self.assertRaises(ValueError):
            validate_world_event(self.domain, dict(event, resource_deltas=opening[:-1]), transaction=record,
                                 resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})

    def sale_event(self, *, commission=False, partial=False):
        _, escrow = self.settled_with_escrow()["reservations"]
        escrow["status"] = "consumed"
        material = dict(escrow, reservation_ref="material", resource_ref="lot.b", kind="cultivation_material",
                        controller_ref="b", quantity=3)
        if commission:
            record = dict(self.settled(30), kind="commission", roles={"client": "a", "contractor": "b"},
                          terms=dict(item_ref="lot.b", quantity=3, fee_stones=5, deliver_within_s=20),
                          reservations=[escrow])
        else:
            record = dict(self.settled(30), kind="trade", roles={"buyer": "a", "seller": "b"},
                          terms=dict(item_ref="lot.b", quantity=3, price_stones=5, exchange_within_s=20),
                          reservations=[escrow, material])
        cutoff = 8 if partial else 3
        before = [self.stock("wallet.a", "a", 20, "spirit_stones"),
                  self.stock("wallet.b", "b", 10, "spirit_stones"),
                  self.stock("lot.b", "b", cutoff, "cultivation_material")]
        after = [dict(before[0], quantity=15), dict(before[1], quantity=15)]
        delivery = "lot.split" if partial else "lot.b"
        if partial:
            after.append(dict(before[2], quantity=5))
        after.append(dict(before[2], resource_ref=delivery, quantity=3, owner_ref="a"))
        entries = [self.posting("wallet.a", "a", "spirit_stones", "escrow", -5),
                   self.posting("wallet.b", "b", "spirit_stones", "owned", 5),
                   self.posting("lot.b", "b", "cultivation_material", "owned" if commission else "reserved", -3),
                   self.posting(delivery, "a", "cultivation_material", "owned", 3)]
        event = self.transaction_event(record, "atomic_settle", "settle", command_id="c1", actor_ref="b" if commission else "a",
                                       action_template="commission.deliver" if commission else "trade.complete", resource_deltas=entries)
        return event, dict(transaction=record, resources_before=before, resources_after=after,
                           ownership={"actor_refs": ["a", "b"]})

    def test_f21_sale_pays_the_seller_and_delivers_the_exact_signed_material(self):
        for partial in (False, True):
            event, context = self.sale_event(partial=partial)
            validate_world_event(self.domain, event, **context)
            with self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(event, resource_deltas=event["resource_deltas"][:-1]), **context)
            entries = deepcopy(event["resource_deltas"])
            entries[1].update(resource_ref="wallet.a", account_ref="a")
            with self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(event, resource_deltas=entries), **context)
            duplicate_wallet = self.stock("wallet.b.extra", "b", 0, "spirit_stones")
            with self.assertRaisesRegex(ValueError, "one spirit-stone wallet"):
                validate_world_event(self.domain, event, **dict(context,
                    resources_before=[*context["resources_before"], duplicate_wallet],
                    resources_after=[*context["resources_after"], duplicate_wallet]))

    def test_f21_commission_checks_delivery_and_actual_ownership(self):
        event, context = self.sale_event(commission=True, partial=True)
        validate_world_event(self.domain, event, **context)
        for changes in ({"owner_ref": "b"}, {"quantity": 4}):
            after = deepcopy(context["resources_after"])
            after[-1].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_world_event(self.domain, event, **dict(context, resources_after=after))
        entries = deepcopy(event["resource_deltas"])
        entries[2]["quantity_delta"] = -4
        with self.assertRaises(ValueError):
            validate_world_event(self.domain, dict(event, resource_deltas=entries), **context)

    def test_f21_trade_timeout_returns_material_and_margin_to_distinct_owners(self):
        _, context = self.sale_event()
        record = context["transaction"]
        record.update(phase="failed", terminal_at_s=45, outcome_cause="fulfillment_expired")
        for row in record["reservations"]:
            row["status"] = "released"
        entries = [self.posting("wallet.a", "a", "spirit_stones", "escrow", -5),
                   self.posting("wallet.a", "a", "spirit_stones", "owned", 5),
                   self.posting("lot.b", "b", "cultivation_material", "reserved", -3),
                   self.posting("lot.b", "b", "cultivation_material", "owned", 3)]
        event = self.transaction_event(record, "release_remaining", "expire", resource_deltas=entries)
        context["resources_after"] = deepcopy(context["resources_before"])
        validate_world_event(self.domain, event, **context)
        with self.assertRaises(ValueError):
            validate_world_event(self.domain, dict(event, resource_deltas=entries[:-1]), **context)
        context["resources_after"][-1]["owner_ref"] = "a"
        with self.assertRaisesRegex(ValueError, "ownership"):
            validate_world_event(self.domain, event, **context)

    def test_f21_commission_command_cannot_substitute_item_or_amount(self):
        _, context = self.sale_event(commission=True)
        terminal = context["transaction"]
        running = dict(terminal, phase="executing", terminal_at_s=None, outcome_cause=None,
                       reservations=[dict(row, status="held") for row in terminal["reservations"]])
        command = dict(template="commission.deliver", actor_ref="b", observed_at_s=29,
                       terms=dict(transaction_ref="loan.a", expected_version=1, item_ref="lot.b", quantity=3))
        validate_command_transition(self.domain, command, running, terminal, 30)
        for changes in ({"item_ref": "lot.other"}, {"quantity": 2}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "signed item and quantity"):
                validate_command_transition(self.domain, dict(command, terms=dict(command["terms"], **changes)),
                                            running, terminal, 30)

    def test_f21_result_requires_the_canonical_posting_before_disclosure(self):
        record = dict(self.settled_with_escrow(), phase="failed", outcome_cause="no_fault")
        stocks, entries = self.loan_closing_ledger()
        disclosure = dict(recipient_ref="a", observed_at_s=31, kind="transaction_result",
            payload=dict(subject_ref="loan.a", phase="failed", cause="no_fault", firsthand=True))
        event = self.transaction_event(record, "release_remaining", "fail", resource_deltas=entries,
                                       disclosures=[disclosure])
        context = dict(transaction=record, resources_before=stocks, resources_after=stocks,
                       ownership={"actor_refs": ["a", "b"]})
        observed, = personal_observations(self.domain, event, "a", 31, **context)
        self.assertEqual(observed["payload"]["cause"], "no_fault")
        for changes in ({"resource_deltas": []}, {"effect": "refund_remaining"}):
            with self.assertRaises(ValueError):
                personal_observations(self.domain, dict(event, **changes), "a", 31, **context)

    def test_f22_activity_end_cannot_post_assets_or_disclose_a_phantom_change(self):
        activity = dict(activity_ref="work.a", kind="practice", transaction_ref=None, created_at_s=1,
                        time_reservation_refs=["time.a"], phase="completed",
                        actual_start_s=10, actual_end_s=30, outcome_cause="completed")
        booking = dict(reservation_ref="time.a", actor_ref="a", transaction_ref=None, activity_ref="work.a",
                       reserved_at_s=1, start_s=10, end_s=30, status="completed", released_at_s=30)
        event = self.authority_event("activity_ended", activity_ref="work.a")
        context = dict(activity=activity, activity_reservations=[booking])
        validate_world_event(self.domain, event, **context)
        for entry in (self.posting("lot.phantom", "a", "cultivation_material", "owned", 8),
                      self.posting("wallet.a", "b", "spirit_stones", "owned", -5),
                      self.posting("wallet.a", "a", "spirit_stones", "use_right", 1)):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                validate_world_event(self.domain, dict(event, resource_deltas=[entry]), **context)
        forged = self.posting("wallet.a", "a", "spirit_stones", "owned", 1)
        disclosure = dict(recipient_ref="a", observed_at_s=30, kind="own_resource_delta",
                          payload={key: value for key, value in forged.items() if key != "account_ref"})
        for deltas in ([], [forged]):
            with self.subTest(deltas=deltas), self.assertRaises(ValueError):
                personal_observations(self.domain, dict(event, resource_deltas=deltas, disclosures=[disclosure]),
                                      "a", 30, **context)
        with self.assertRaisesRegex(ValueError, "resource snapshots"):
            validate_world_event(self.domain, event, **context, resources_before=[],
                                 resources_after=[self.stock("lot.phantom", "a", 1, "cultivation_material")])

    @unittest.skipUnless(Draft202012Validator, "Draft 2020-12 check needs the development jsonschema library")
    def test_f22_activity_end_resource_gate_is_in_the_schema(self):
        _, schema = load_domain()
        view = {"$ref": "#/$defs/world_event", "$defs": schema["$defs"]}
        validator = Draft202012Validator(view)
        event = self.authority_event("activity_ended", activity_ref="work.a")
        validator.validate(event)
        delta = self.posting("wallet.a", "a", "spirit_stones", "owned", 1)
        self.assertFalse(validator.is_valid(dict(event, resource_deltas=[delta])))

    def test_f23_world_assets_bind_registered_people_sects_and_organizations(self):
        resources = [self.stock("wallet.a", "a", 5, "spirit_stones"),
                     self.stock("f.sect", "sect.1", 1, "furnace"),
                     self.stock("lot.guild", "org.1", 2, "cultivation_material"),
                     self.stock("wallet.guild", "org.1", 9, "spirit_stones")]
        state = dict(at_s=0, actor_refs=["a"], transactions=[], person_reservations=[], activities=[],
                     resources=resources, collective_owners=[dict(owner_ref="sect.1", kind="sect"),
                                                               dict(owner_ref="org.1", kind="organization")])
        validate_world_state(self.domain, state)
        for owner in ("unlisted", "wallet.a"):
            with self.subTest(owner=owner), self.assertRaisesRegex(ValueError, "registered owner"):
                validate_world_state(self.domain, dict(state, resources=[dict(resources[0], owner_ref=owner)]))
        for invalid in (dict(owner_ref="a", kind="sect"), dict(owner_ref="org.2", kind="wallet"),
                        dict(owner_ref="org.1", kind="sect"), dict(owner_ref="wallet.a", kind="organization")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_world_state(self.domain,
                    dict(state, collective_owners=[*state["collective_owners"], invalid]))

    def test_f23_transaction_ledger_rejects_unregistered_owner_or_account_alias(self):
        event, context = self.sale_event()
        for actors in (["a"], "ab"):
            with self.subTest(actors=actors), self.assertRaisesRegex(ValueError, "registered"):
                validate_world_event(self.domain, event, **dict(context, ownership={"actor_refs": actors}))
        bogus = self.stock("wallet.unknown", "unknown", 1, "spirit_stones")
        with self.assertRaisesRegex(ValueError, "registered owner"):
            validate_world_event(self.domain, event, **dict(context, ownership={"actor_refs": ["a", "b"]},
                resources_before=[*context["resources_before"], bogus], resources_after=[*context["resources_after"], bogus]))
        entries = deepcopy(event["resource_deltas"])
        entries[1]["account_ref"] = "wallet.b"
        with self.assertRaisesRegex(ValueError, "registered account"):
            validate_world_event(self.domain, dict(event, resource_deltas=entries), **dict(context,
                                 ownership={"actor_refs": ["a", "b"]}))
