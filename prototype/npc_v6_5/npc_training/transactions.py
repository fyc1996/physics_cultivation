"""P1-02 transaction execution over the frozen P0-03 lifecycle."""

from copy import deepcopy

from .domain import next_phase
from .transaction_actions import ACTION_TERMS, REMEDY_VALID_FOR_S, validate_transaction_action
from .transaction_ledger import make_reservations, plan_postings, protection, remedy_postings, wallet
from .world_ledger import reference, whole
from .world_semantics import (BEFORE_CONFIRMATION, TERMINAL, personal_observations, terminal_causes,
                              validate_command_transition, validate_person_time, validate_transaction,
                              validate_transition)


NOTE_COMMANDS = {
    "dispute_opened": "transaction.dispute",
    "dispute_closed": "transaction.dispute.reply",
    "remedy_proposed": "transaction.compensate",
    "remedy_accepted": "transaction.remedy.reply",
    "remedy_rejected": "transaction.remedy.reply",
    "remedy_withdrawn": "transaction.remedy.withdraw",
}
DISPUTE_COMMANDS = frozenset(NOTE_COMMANDS.values())


def remedy_job_ref(transaction_ref, version):
    return f"{transaction_ref}:remedy_deadline:{version}"


def deadline(record):
    phase = record["phase"]
    if phase in BEFORE_CONFIRMATION:
        return record["offer_expires_at_s"]
    if phase == "confirmed":
        return whole(record["scheduled_start_at_s"] + 1)
    return record["fulfillment_due_at_s"]


def job_ref(record, kind):
    return f"{record['transaction_ref']}:{record['terms_version']}:{record['phase']}:{kind}"


def signature(actor, record):
    return dict(actor_ref=actor, terms_version=record["terms_version"], signed_at_s=record["offer_issued_at_s"])


class TransactionBook:
    def __init__(self, goals):
        self.records = {}
        self.disputes = {}
        self.outcomes = {}
        self.contributions = {}
        self.goals = dict(goals)
        for goal, seconds in self.goals.items():
            if not reference(goal):
                raise ValueError("invalid cooperation goal reference")
            whole(seconds, minimum=1)

    def protected(self, world):
        return protection(self.records, world._ledger.checkpoint()[0], disputes=self.disputes)

    def view(self, actor):
        records = [deepcopy(tx) for tx in self.records.values() if actor in tx["roles"].values()]
        disputes = [deepcopy(self.disputes[row["transaction_ref"]]) for row in records
                    if row["transaction_ref"] in self.disputes]
        outcomes = [deepcopy(self.outcomes[row["transaction_ref"]][actor]) for row in records
                    if row["transaction_ref"] in self.outcomes]
        contributions = {row["transaction_ref"]: deepcopy(self.contributions[row["transaction_ref"]])
                         for row in records if row["transaction_ref"] in self.contributions}
        return records, disputes, outcomes, contributions

    def execute(self, world, actor, command):
        action = command["action"]
        template, terms = action["template"], action["terms"]
        domain, now = world._domain, world._at_s
        validate_transaction_action(domain, template, terms, world._schema)
        if template in ACTION_TERMS:
            return self._dispute(world, actor, command)
        spec = domain["action_templates"][template]
        event = spec["event"]
        if event == "offer":
            record = self._offer(world, actor, spec["transaction_kind"], terms)
            ref = self._commit(world, None, record, event, action, command["command_id"])
            return [ref], record
        before = self._find(actor, terms)
        after = deepcopy(before)
        after["phase"] = next_phase(domain["transaction_protocol"], before["phase"], event)
        if event == "counter":
            self._set_offer(after, actor, now, terms, terms["revised_terms"])
            self._validate_item(world, after)
        elif event == "confirm":
            self._confirm(world, actor, after)
        elif event == "start":
            after["started_at_s"] = now
            if before["kind"] == "cooperation" and any(ref in world._busy for ref in before["roles"].values()):
                raise ValueError("cooperation_participant_busy")
        elif event == "settle":
            if before["kind"] == "cooperation" and not self._goal_met(before):
                raise ValueError("cooperation_goal_unfulfilled")
            self._terminate(world, before, after, event, "completed")
        elif event in {"cancel", "decline", "breach"}:
            if event == "cancel" and before["phase"] in BEFORE_CONFIRMATION and actor != before["offer_author_ref"]:
                raise ValueError("only_offer_author_may_withdraw")
            cause = next(iter(terminal_causes(domain["transaction_protocol"], before["phase"], event)))
            self._terminate(world, before, after, event, cause)
        validate_command_transition(domain, action, before, after, now, world._schema)
        ref = self._commit(world, before, after, event, action, command["command_id"])
        return [ref], after

    def _find(self, actor, terms):
        ref = terms.get("transaction_ref")
        record = self.records.get(ref) if reference(ref) else None
        if record is None or actor not in record["roles"].values():
            raise ValueError("transaction_not_visible")
        if type(terms.get("expected_version")) is not int or terms["expected_version"] != record["terms_version"]:
            raise ValueError("stale_transaction_version")
        return record

    def _offer(self, world, actor, kind, terms):
        counterparty = terms["counterparty_ref"]
        if (counterparty == actor or counterparty not in world._registered_actors
                or world._actors[counterparty]["lifespan_end_s"] <= world._at_s
                or world._actors[counterparty]["site_ref"] != world._actors[actor]["site_ref"]):
            raise ValueError("counterparty_not_available")
        spec = world._domain["transaction_protocol"]["kind_roles"][kind]
        record = dict(transaction_ref=f"tx.{len(self.records)+1}", kind=kind, linked_transaction_ref=None,
                      phase="offered", roles={spec["originator"]: actor, spec["counterparty"]: counterparty},
                      created_at_s=world._at_s, terms_version=0, confirmed_at_s=None, scheduled_start_at_s=None,
                      started_at_s=None, fulfillment_due_at_s=None, terminal_at_s=None, outcome_cause=None, reservations=[])
        fields = set(terms) - {"counterparty_ref", "offer_valid_for_s", "start_not_before_s", "start_before_s"}
        self._set_offer(record, actor, world._at_s, terms, {key: terms[key] for key in sorted(fields)})
        self._validate_item(world, record)
        return record

    @staticmethod
    def _validate_item(world, record):
        kind = record["kind"]
        if kind == "cooperation":
            return
        stock = world._ledger.checkpoint()[0].get(record["terms"]["item_ref"])
        expected_kind = "furnace" if kind == "borrow" else "cultivation_material"
        if stock is None or stock["kind"] != expected_kind:
            raise ValueError("unregistered_or_incompatible_transaction_item")
        required_owner = {"borrow": "lender", "trade": "seller"}.get(kind)
        if required_owner is not None and stock["owner_ref"] != record["roles"][required_owner]:
            raise ValueError("transaction_item_owner_does_not_match_party")

    def _set_offer(self, record, actor, now, window, terms):
        terms = {key: int(value) if key in {"quantity", "return_within_s", "exchange_within_s",
                 "deliver_within_s", "activity_s", "price_stones", "deposit_stones", "fee_stones"} else value
                 for key, value in terms.items()}
        if record["kind"] == "cooperation" and (terms["goal_ref"] not in self.goals
                or terms["activity_s"] < self.goals[terms["goal_ref"]]):
            raise ValueError("invalid_cooperation_goal_or_duration")
        if window["start_before_s"] <= now:
            raise ValueError("start_window_expired")
        record.update(terms=deepcopy(terms), terms_version=whole(record["terms_version"] + 1), offer_author_ref=actor,
                      offer_issued_at_s=now, offer_expires_at_s=whole(now + int(window["offer_valid_for_s"])),
                      start_not_before_s=int(window["start_not_before_s"]), start_before_s=int(window["start_before_s"]))
        record["signatures"] = [signature(actor, record)]

    def _confirm(self, world, actor, record):
        now = world._at_s
        if any(world._actors[ref]["lifespan_end_s"] <= now for ref in record["roles"].values()):
            raise ValueError("transaction_party_not_alive")
        start = max(now, record["start_not_before_s"])
        duration_key = world._domain["transaction_protocol"]["kind_roles"][record["kind"]]["duration_field"]
        due = whole(start + int(record["terms"][duration_key]))
        record.update(confirmed_at_s=now, scheduled_start_at_s=start, fulfillment_due_at_s=due)
        record["signatures"].append(dict(signature(actor, record), signed_at_s=now))
        record["reservations"] = make_reservations(record, world._ledger.checkpoint()[0], self.records,
                                                       disputes=self.disputes)

    def _terminate(self, world, before, after, event, cause):
        after.update(terminal_at_s=world._at_s, outcome_cause=cause)
        spec = world._domain["transaction_protocol"]["terminal_reservation_disposition"]
        for row in after["reservations"]:
            row["status"] = spec["completed"][after["kind"]][row["kind"]] if cause == "completed" else "released"

    def contribution(self, world, actor, ref, version):
        record = self._find(actor, dict(transaction_ref=ref, expected_version=version))
        if record["kind"] != "cooperation" or record["phase"] != "executing":
            raise ValueError("cooperation_not_executing")
        if any(world._actors[ref]["lifespan_end_s"] <= world._at_s or
               world._busy.get(ref) != self._activity_ref(record) for ref in record["roles"].values()):
            raise ValueError("cooperation_participant_not_working")
        elapsed = world._at_s - record["started_at_s"]
        needed = self.goals[record["terms"]["goal_ref"]]
        if elapsed < needed:
            raise ValueError("cooperation_work_time_not_met")
        reports = self.contributions.setdefault(ref, {})
        if actor in reports:
            return deepcopy(reports[actor])
        evidence = dict(actor_ref=actor, goal_ref=record["terms"]["goal_ref"], worked_s=elapsed, at_s=world._at_s)
        evidence["event_ref"] = self._note(world, record, actor, "contribution", evidence, f"{ref}:work:{actor}")
        reports[actor] = evidence
        return deepcopy(evidence)

    def _goal_met(self, record):
        return self.contributions.get(record["transaction_ref"], {}).keys() == set(record["roles"].values())

    def due(self, world, job_id, ref, *, completion):
        before = self.records[ref]
        if completion:
            if not self._goal_met(before):
                return None
            event, phase, cause = "complete_due", "settled", "completed"
        else:
            event, phase = "expire", "failed"
            cause = next(iter(terminal_causes(world._domain["transaction_protocol"], before["phase"], event)))
        return self._system_end(world, before, event, phase, cause, job_id)

    def actor_expired(self, world, actor, job_id):
        for record in list(self.records.values()):
            if (record["phase"] in {"confirmed", "executing"} and actor in record["roles"].values()
                    and world._at_s < deadline(record)):
                self._system_end(world, record, "fail", "failed", "no_fault", job_id)

    def _system_end(self, world, before, event, phase, cause, job_id):
        after = dict(deepcopy(before), phase=phase)
        self._terminate(world, before, after, event, cause)
        validate_transition(world._domain, before, after, event, None, world._at_s)
        return self._commit(world, before, after, event, None, None, job_id)

    @staticmethod
    def _activity_ref(record):
        return f"{record['transaction_ref']}.cooperation"

    def _sync_cooperation(self, world, record):
        if record["kind"] != "cooperation" or record["confirmed_at_s"] is None:
            return None, []
        ref = self._activity_ref(record)
        phase = record["phase"]
        if phase == "confirmed":
            start, end, confirmed = (record[key] for key in
                                    ("scheduled_start_at_s", "fulfillment_due_at_s", "confirmed_at_s"))
            bookings = [dict(reservation_ref=f"{ref}.{actor}", actor_ref=actor, activity_ref=ref,
                             transaction_ref=record["transaction_ref"], reserved_at_s=confirmed,
                             start_s=start, end_s=end, status="held", released_at_s=None)
                        for actor in sorted(record["roles"].values())]
            activity = dict(activity_ref=ref, kind="cooperation", transaction_ref=record["transaction_ref"],
                            time_reservation_refs=[row["reservation_ref"] for row in bookings], phase="scheduled",
                            actual_start_s=None, actual_end_s=None, outcome_cause=None, created_at_s=confirmed)
            validate_person_time([*world._reservations.values(), *bookings], [*world._activities.values(), activity])
        else:
            activity = deepcopy(world._activities[ref])
            bookings = [deepcopy(world._reservations[key]) for key in activity["time_reservation_refs"]]
            if phase == "executing":
                activity.update(phase="running", actual_start_s=record["started_at_s"])
                for row in bookings:
                    row["status"] = "running"
                    world._busy[row["actor_ref"]] = ref
            elif phase in TERMINAL:
                phase_name = "completed" if phase == "settled" else phase
                activity.update(phase=phase_name, actual_end_s=record["terminal_at_s"], outcome_cause=record["outcome_cause"])
                for row in bookings:
                    row.update(status="completed" if phase == "settled" else "released",
                               released_at_s=record["terminal_at_s"])
                    if world._busy.get(row["actor_ref"]) == ref:
                        del world._busy[row["actor_ref"]]
        world._activities[ref] = activity
        for row in bookings:
            world._reservations[row["reservation_ref"]] = row
        return activity, bookings

    def _commit(self, world, before, record, event, action, command_id, scheduled_ref=None):
        domain = world._domain
        protocol = domain["transaction_protocol"]
        tx_ref, phase = record["transaction_ref"], record["phase"]
        validate_transaction(domain, record, world._schema)
        old_phase = before["phase"] if before else None
        effect = "record_offer" if before is None else next(row["effects"][0] for row in protocol["transitions"]
                                                           if row["phase"] == old_phase and row["event"] == event)
        candidate, postings, stocks_before, stocks_after = world._ledger.checkpoint(), [], [], []
        if effect in protocol["ledger_posting"]["transition_effects"].values():
            candidate, postings, stocks_before, stocks_after = plan_postings(world, record, event)
        activity, bookings = self._sync_cooperation(world, record)
        actor = action["actor_ref"] if action else None
        template = action["template"] if action else None
        event_data = world._world_event(effect=effect, command_id=command_id, actor_ref=actor, template=template)
        event_data.update(transaction_ref=tx_ref, activity_ref=activity["activity_ref"] if activity else None,
                          transaction_event=dict(event=event, before_phase=old_phase, after_phase=phase,
                                                 outcome_cause=record["outcome_cause"]), resource_deltas=postings)
        participants = sorted(record["roles"].values())
        if phase in TERMINAL:
            for participant in participants:
                event_data["disclosures"].append(dict(recipient_ref=participant, observed_at_s=world._at_s,
                    kind="transaction_result", payload=dict(subject_ref=tx_ref, phase=phase,
                    cause=record["outcome_cause"], firsthand=record["started_at_s"] is not None)))
        for row in postings:
            event_data["disclosures"].append(dict(recipient_ref=row["account_ref"], observed_at_s=world._at_s,
                kind="own_resource_delta", payload={key: value for key, value in row.items() if key != "account_ref"}))
        ownership = {"actor_refs": sorted(world._registered_actors), "collective_owners": world._collectives}
        context = dict(transaction=record, activity=activity, activity_reservations=bookings)
        if event in protocol["ledger_posting"]["transition_effects"]:
            context.update(resources_before=stocks_before, resources_after=stocks_after, ownership=ownership)
        delivered = {person: personal_observations(domain, event_data, person, world._at_s, **context)
                     for person in participants}
        ref = world._publish("transaction_transition", dict(event=event_data, before=before, transaction=record,
                    activity=activity, bookings=bookings, resources_before=stocks_before, resources_after=stocks_after),
                    source_kind="scheduled" if scheduled_ref else "actor_command",
                    source_ref=scheduled_ref or command_id, actors=participants,
                    resources={row["resource_ref"] for row in postings})
        world._ledger.publish(candidate)
        self.records[tx_ref] = record
        self._reschedule(world, before, record, scheduled_ref)
        for person, rows in delivered.items():
            world._results[person].extend(rows)
        if phase in TERMINAL:
            self.outcomes[tx_ref] = {person: dict(transaction_ref=tx_ref, peer_ref=next(p for p in participants if p != person),
                source_event_ref=ref, observed_at_s=world._at_s, cause=record["outcome_cause"],
                relationship_signal=("fulfilled" if phase == "settled" else
                                     "peer_breach" if event == "breach" and person != actor else None))
                                     for person in participants}
        return ref

    def _reschedule(self, world, before, after, current_job):
        if before is not None:
            for kind in ("transaction_deadline", "transaction_completion"):
                ref = job_ref(before, kind)
                job = world._queue.record(ref)
                if ref != current_job and job and job["status"] in {"pending", "failed"}:
                    world._queue.close(ref, "invalidated")
        if after["phase"] in TERMINAL:
            return
        tick = deadline(after)
        kinds = ["transaction_deadline"]
        if after["kind"] == "cooperation" and after["phase"] == "executing":
            kinds.append("transaction_completion")
        for kind in kinds:
            world._queue.schedule(job_ref(after, kind), kind, tick, {"transaction_ref": after["transaction_ref"]})

    @staticmethod
    def _note(world, record, actor, operation, details, source, *, scheduled=False):
        return world._publish("transaction_note", dict(transaction_ref=record["transaction_ref"], actor_ref=actor,
                              roles=record["roles"], terms_version=record["terms_version"], operation=operation,
                              command_id=None if scheduled else source,
                              details=details), source_kind="scheduled" if scheduled else "actor_command",
                              source_ref=source, actors=record["roles"].values(),
                              resources=[row["resource_ref"] for row in details.get("escrow_postings", ())])

    @staticmethod
    def _held_proposal(case, expected_version):
        proposal = case["proposal"]
        if proposal is None or proposal["status"] != "held" or proposal["proposal_version"] != expected_version:
            raise ValueError("reply_requires_current_held_compensation")
        return proposal

    def _propose_remedy(self, world, record, case, actor, stones):
        whole(stones, minimum=1)
        previous = case["proposal"]
        if record["phase"] not in {"failed", "canceled"} or previous is not None and previous["status"] == "held":
            raise ValueError("open_dispute_without_proposal_required")
        stocks = world._ledger.checkpoint()[0]
        source = wallet(stocks, actor)
        if stocks[source]["quantity"] - self.protected(world).get(source, (0, None))[0] < stones:
            raise ValueError("insufficient_unreserved_compensation")
        recipient_wallet = wallet(stocks, next(person for person in record["roles"].values() if person != actor))
        version = 1 if previous is None else whole(previous["proposal_version"] + 1)
        expiry = whole(world._at_s + REMEDY_VALID_FOR_S)
        ref = record["transaction_ref"]
        proposal = dict(payer=actor, stones=stones, wallet_ref=source, recipient_wallet_ref=recipient_wallet,
                        proposal_version=version, status="held", proposed_at_s=world._at_s, expires_at_s=expiry)
        world._queue.schedule(remedy_job_ref(ref, version), "remedy_deadline", expiry,
                              dict(transaction_ref=ref, proposal_version=version))
        case.update(proposal=proposal, escrow_postings=remedy_postings(proposal))

    def _release_remedy(self, world, record, case, status):
        proposal = case["proposal"]
        proposal["status"] = status
        case["escrow_postings"] = remedy_postings(proposal)
        if status != "expired":
            world._queue.close(remedy_job_ref(record["transaction_ref"], proposal["proposal_version"]), "invalidated")

    def _resolve_remedy(self, world, record, case, actor, terms):
        proposal = self._held_proposal(case, terms["proposal_version"])
        if actor == proposal["payer"]:
            raise ValueError("reply_requires_the_other_party")
        accepted = terms["accept"]
        self._release_remedy(world, record, case, "paid" if accepted else "rejected")
        case["status"] = "resolved" if accepted else "unresolved"
        if not accepted:
            return []
        resource_command = f"{record['transaction_ref']}:remedy"
        receipt = world._execute_resource(dict(command_id=resource_command, operations=[
            dict(operation="transfer", resource_ref=proposal["wallet_ref"], owner_ref=proposal["payer"],
                 recipient_ref=actor, quantity=proposal["stones"])]), "authority_command", resource_command)
        if receipt["decision"] == "rejected":
            raise ValueError(receipt["reason"])
        case["payment_event_ref"] = receipt["event_refs"][0]
        return receipt["event_refs"]

    def expire_remedy(self, world, job_id, transaction_ref, proposal_version):
        record, case = self.records[transaction_ref], self.disputes[transaction_ref]
        proposal = self._held_proposal(case, proposal_version)
        if proposal["expires_at_s"] != world._at_s or case["status"] != "open":
            raise ValueError("compensation_expiry_mismatch")
        self._release_remedy(world, record, case, "expired")
        return self._case_note(world, record, case, None, "remedy_expired", job_id, scheduled=True)

    def _case_note(self, world, record, case, actor, operation, source, *, scheduled=False):
        case["last_event_ref"] = self._note(world, record, actor, operation,
            {key: value for key, value in case.items() if key != "last_event_ref"}, source, scheduled=scheduled)
        return case["last_event_ref"]

    def _dispute(self, world, actor, command):
        action = command["action"]
        template, terms = action["template"], action["terms"]
        record = self._find(actor, terms)
        ref = record["transaction_ref"]
        if record["phase"] not in TERMINAL:
            raise ValueError("disputes_require_a_terminal_outcome")
        case = self.disputes.get(ref)
        events = []
        if template == "transaction.dispute":
            if case is not None:
                raise ValueError("dispute_already_registered")
            case = dict(opened_by=actor, status="open", reason=terms["reason"],
                        outcome_event_ref=self.outcomes[ref][actor]["source_event_ref"], proposal=None,
                        escrow_postings=[])
            self.disputes[ref] = case
            operation = "dispute_opened"
        else:
            if case is None or case["status"] != "open":
                raise ValueError("open_dispute_required")
            if template == "transaction.compensate":
                self._propose_remedy(world, record, case, actor, terms["offer_stones"])
                operation = "remedy_proposed"
            elif template == "transaction.remedy.reply":
                events.extend(self._resolve_remedy(world, record, case, actor, terms))
                operation = "remedy_accepted" if terms["accept"] else "remedy_rejected"
            elif template == "transaction.remedy.withdraw":
                proposal = self._held_proposal(case, terms["proposal_version"])
                if actor != proposal["payer"]:
                    raise ValueError("only_the_proposer_may_withdraw")
                self._release_remedy(world, record, case, "withdrawn")
                operation = "remedy_withdrawn"
            else:
                proposal = case["proposal"]
                if actor == case["opened_by"] or proposal is not None and proposal["status"] == "held":
                    raise ValueError("reply_requires_the_other_party_and_no_held_compensation")
                case.update(status="resolved" if terms["accept"] else "unresolved", escrow_postings=[])
                operation = "dispute_closed"
        events.append(self._case_note(world, record, case, actor, operation, command["command_id"]))
        return events, record


def _dispute_terms(domain, entry, binding):
    data = entry["data"]
    if not isinstance(binding, dict):
        raise ValueError("invalid dispute command receipt binding")
    command, receipt = binding.get("command", {}), binding.get("receipt", {})
    if not isinstance(command, dict) or not isinstance(receipt, dict) or not isinstance(command.get("action"), dict):
        raise ValueError("dispute note has no matching accepted command")
    action = command["action"]
    template, terms = action.get("template"), action.get("terms")
    if (command.get("command_id") != data["command_id"] or receipt.get("command_id") != data["command_id"]
            or action.get("actor_ref") != data["actor_ref"] or template != NOTE_COMMANDS[data["operation"]]
            or receipt.get("decision") != "accepted" or receipt.get("at_s") != entry["at_s"]
            or receipt.get("transaction_ref") != data["transaction_ref"]
            or receipt.get("transaction_version") != data["terms_version"]
            or not isinstance(receipt.get("event_refs"), list) or not receipt["event_refs"]
            or receipt["event_refs"][-1] != entry["event_ref"]
            or (not data["details"].get("payment_event_ref") and receipt["event_refs"] != [entry["event_ref"]])):
        raise ValueError("dispute note has no matching accepted command")
    validate_transaction_action(domain, template, terms)
    if terms["transaction_ref"] != data["transaction_ref"] or terms["expected_version"] != data["terms_version"]:
        raise ValueError("dispute command terms differ from its authoritative note")
    return terms


def _replay_dispute(entry, tx, previous, terminal_ref, terms):
    data = entry["data"]
    operation, actor, claimed = (data[key] for key in ("operation", "actor_ref", "details"))
    if operation == "dispute_opened":
        if previous is not None:
            raise ValueError("duplicate dispute opening in history")
        if actor != claimed.get("opened_by"):
            raise ValueError("dispute opener differs from its event actor")
        expected = dict(opened_by=actor, status="open", reason=terms["reason"], proposal=None,
                        outcome_event_ref=terminal_ref, escrow_postings=[])
    else:
        if previous is None or previous["status"] != "open":
            raise ValueError("dispute history requires an open predecessor")
        expected = {key: value for key, value in previous.items() if key != "last_event_ref"}
        prior = previous["proposal"]
        held = prior is not None and prior["status"] == "held"
        if operation == "dispute_closed":
            if actor == previous["opened_by"] or held:
                raise ValueError("dispute close requires the other party and no held compensation")
            expected.update(status="resolved" if terms["accept"] else "unresolved", escrow_postings=[])
        else:
            proposal = claimed["proposal"]
            if operation == "remedy_proposed":
                version = 1 if prior is None else prior["proposal_version"] + 1
                if (tx["phase"] not in {"failed", "canceled"} or held or proposal["proposal_version"] != version
                        or actor != proposal["payer"] or terms["offer_stones"] != proposal["stones"]
                        or proposal["proposed_at_s"] != entry["at_s"]
                        or proposal["expires_at_s"] != entry["at_s"] + REMEDY_VALID_FOR_S):
                    raise ValueError("compensation history contains an invalid hold")
            else:
                if (not held or proposal != dict(prior, status=proposal["status"])
                        or operation != "remedy_expired" and (terms["proposal_version"] != prior["proposal_version"]
                                                             or entry["at_s"] >= prior["expires_at_s"])
                        or operation in {"remedy_accepted", "remedy_rejected"} and (
                            actor == prior["payer"] or terms["accept"] != (operation == "remedy_accepted"))
                        or operation == "remedy_withdrawn" and actor != prior["payer"]):
                    raise ValueError("compensation history does not release the original held proposal")
                if operation == "remedy_accepted":
                    expected["status"] = "resolved"
                    expected["payment_event_ref"] = claimed.get("payment_event_ref")
                elif operation == "remedy_rejected":
                    expected["status"] = "unresolved"
            expected.update(proposal=proposal, escrow_postings=remedy_postings(proposal))
    if claimed != expected:
        raise ValueError("dispute note does not match its authorized state transition")
    return dict(expected, last_event_ref=entry["event_ref"])


def validate_transaction_journal(domain, snapshot, journal):
    latest = {}
    terminal_events = {}
    cases = {}
    state = snapshot.get("transaction_state", {})
    bindings = state.get("dispute_commands", {})
    if not isinstance(bindings, dict):
        raise ValueError("dispute command receipts must be indexed by note event")
    used_bindings = set()
    command_keys = set()
    for ref, entry in journal.items():
        data = entry["data"]
        if entry["kind"] == "transaction_transition":
            tx = data["transaction"]
            tx_ref = tx["transaction_ref"]
            if data["before"] != latest.get(tx_ref):
                raise ValueError("transaction journal predecessor does not match its prior event")
            latest[tx_ref] = tx
            if tx["phase"] in TERMINAL:
                terminal_events[tx_ref] = entry
        elif entry["kind"] == "transaction_note":
            tx = latest.get(data["transaction_ref"])
            valid_phases = {"executing"} if data["operation"] == "contribution" else TERMINAL
            if (tx is None or tx["roles"] != data["roles"] or tx["terms_version"] != data["terms_version"]
                    or tx["phase"] not in valid_phases):
                raise ValueError("transaction note differs from its authoritative transaction")
            operation = data["operation"]
            if operation == "contribution":
                if data["command_id"] != f"{data['transaction_ref']}:work:{data['actor_ref']}":
                    raise ValueError("contribution does not bind its work command")
                continue
            tx_ref = data["transaction_ref"]
            terms = None
            if operation != "remedy_expired":
                terms = _dispute_terms(domain, entry, bindings.get(ref, {}))
                key = (data["actor_ref"], data["command_id"])
                if key in command_keys:
                    raise ValueError("dispute command produced more than one note")
                command_keys.add(key)
                used_bindings.add(ref)
            cases[tx_ref] = _replay_dispute(entry, tx, cases.get(tx_ref), terminal_events[tx_ref]["event_ref"], terms)
    if used_bindings != bindings.keys():
        raise ValueError("unmatched dispute command receipts")
    if cases != state.get("disputes", {}):
        raise ValueError("dispute snapshot does not match its complete event history")
    if latest != {row["transaction_ref"]: row for row in snapshot["world"]["transactions"]}:
        raise ValueError("transaction journal does not reconstruct current transaction records")
    for tx_ref, outcomes in snapshot.get("transaction_state", {}).get("outcomes", {}).items():
        entry = terminal_events.get(tx_ref)
        if entry is None:
            raise ValueError("relationship evidence has no terminal event")
        underlying = entry["data"]["event"]
        cause = underlying["transaction_event"]["outcome_cause"]
        for actor, row in outcomes.items():
            signal = ("fulfilled" if cause == "completed" else
                      "peer_breach" if cause == "deliberate_breach" and underlying["actor_ref"] != actor else None)
            if (row["source_event_ref"] != entry["event_ref"] or row["relationship_signal"] != signal
                    or not any(d["recipient_ref"] == actor and d["kind"] == "transaction_result"
                               and d["observed_at_s"] == row["observed_at_s"] for d in underlying["disclosures"])):
                raise ValueError("relationship evidence differs from observed authoritative outcome")
    for tx_ref, case in snapshot.get("transaction_state", {}).get("disputes", {}).items():
        note = journal.get(case.get("last_event_ref"), {})
        if "payment_event_ref" in case:
            payment = journal.get(case["payment_event_ref"], {})
            proposal = case["proposal"]
            operation = dict(operation="transfer", resource_ref=proposal["wallet_ref"], owner_ref=proposal["payer"],
                             recipient_ref=note["data"]["actor_ref"], quantity=proposal["stones"])
            receipt = bindings[note["event_ref"]]["receipt"]
            if (receipt["event_refs"] != [case["payment_event_ref"], note["event_ref"]]
                    or payment.get("kind") != "resource_changed" or payment["sequence"] >= note["sequence"]
                    or payment["at_s"] != note["at_s"] or payment["data"]["operations"] != [operation]
                    or payment["data"]["postings"][1]["resource_ref"] != proposal["recipient_wallet_ref"]
                    or payment["source"] != {"kind": "authority_command", "ref": f"{tx_ref}:remedy"}):
                raise ValueError("compensation must bind its actual ledger event")
    for tx_ref, records in snapshot.get("transaction_state", {}).get("contributions", {}).items():
        for actor, row in records.items():
            note = journal.get(row.get("event_ref"), {})
            details = {key: value for key, value in row.items() if key != "event_ref"}
            if (note.get("kind") != "transaction_note" or note["data"]["operation"] != "contribution"
                    or note["data"]["actor_ref"] != actor or note["data"]["transaction_ref"] != tx_ref
                    or note["data"]["details"] != details):
                raise ValueError("cooperation work lacks its observed event")
