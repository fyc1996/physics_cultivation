"""Semantic checks for P0-03 records. These checks do not execute world effects."""

from copy import deepcopy

from .domain import load_domain, next_phase, validate_action_terms, validate_terms
from .versioning import digest_json

MAX_SECOND = 2**63 - 1
BEFORE_CONFIRMATION = {"offered", "negotiating"}
TERMINAL = {"settled", "failed", "canceled"}
RESERVATION_BUCKETS = {"spirit_stones": "escrow", "cultivation_material": "reserved", "furnace": "use_right"}


def instant(value):
    if (type(value) not in (int, float) or not 0 <= value <= MAX_SECOND
            or (type(value) is float and not value.is_integer())):
        raise ValueError("invalid simulation second")
    return int(value)


def transaction_deadlines(domain, record):
    schedule = record["scheduled_start_at_s"]
    offset = domain["transaction_protocol"]["kind_roles"][record["kind"]]["duration_field"]
    return dict(offer_expires_at_s=instant(record["offer_expires_at_s"]),
        start_missed_at_s=None if schedule is None else instant(instant(schedule) + 1),
        fulfillment_due_at_s=None if schedule is None else instant(instant(schedule) + record["terms"][offset]))


def unique_records(rows, key):
    index = {row[key]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f"duplicate reference: {key}")
    return index


def validate_transaction(domain, record, schema=None):
    protocol = domain["transaction_protocol"]
    phase = record["phase"]
    if phase not in BEFORE_CONFIRMATION | {"confirmed", "executing"} | TERMINAL:
        raise ValueError("invalid transaction phase")
    spec = protocol["kind_roles"].get(record["kind"])
    if spec is None:
        raise ValueError("unknown transaction kind")
    roles = record["roles"]
    if set(roles) != {spec["originator"], spec["counterparty"]} or len(set(roles.values())) != 2:
        raise ValueError("transaction roles must bind two distinct parties")
    parties = set(roles.values())
    author = record["offer_author_ref"]
    if author not in parties:
        raise ValueError("offer author has no transaction role")
    defs = (schema if schema is not None else load_domain()[1])["$defs"]
    validate_terms(record["terms"], defs[protocol["kinds"][record["kind"]]], defs)
    created, issued, expiry, opening, closing = (
        instant(record[key]) for key in ("created_at_s", "offer_issued_at_s", "offer_expires_at_s",
                                         "start_not_before_s", "start_before_s")
    )
    if not created <= issued < expiry or opening >= closing:
        raise ValueError("invalid offer or start timing")
    version = instant(record["terms_version"])
    if (version == 0 or (phase == "offered" and version != 1) or (phase == "negotiating" and version < 2)
            or (version == 1 and (author != roles[spec["originator"]] or created != issued))):
        raise ValueError("invalid offer version or origin")

    signatures = unique_records(record["signatures"], "actor_ref")
    if author not in signatures or instant(signatures[author]["signed_at_s"]) != issued:
        raise ValueError("current offer requires the author's signature at issue time")
    for signer, signature in signatures.items():
        if (signer not in parties or instant(signature["terms_version"]) != version
                or not issued <= instant(signature["signed_at_s"]) < expiry):
            raise ValueError("signature does not bind the current offer version and window")

    confirmed, scheduled, started, due, ended = (record[key] for key in (
        "confirmed_at_s", "scheduled_start_at_s", "started_at_s", "fulfillment_due_at_s", "terminal_at_s"))
    for ts in (confirmed, scheduled, started, due, ended):
        if ts is not None:
            instant(ts)
    cause = record["outcome_cause"]
    if phase in TERMINAL:
        allowed_causes = {
            "settled": {"completed"}, "canceled": {"refused", "withdrawn"},
            "failed": {"offer_expired", "start_missed", "fulfillment_expired", "no_fault",
                       "deliberate_breach", "unattributed"},
        }
        if ended is None or ended < issued or cause not in allowed_causes[phase]:
            raise ValueError("terminal phase has inconsistent time or cause")
    elif ended is not None or cause is not None:
        raise ValueError("nonterminal phase cannot have a settlement cause")
    if confirmed is None:
        if set(signatures) != {author} or any(value is not None for value in (scheduled, started, due)):
            raise ValueError("unconfirmed transaction has signatures or execution records")
        if phase in {"confirmed", "executing", "settled"} or record["reservations"]:
            raise ValueError("unconfirmed transaction has a committed phase or reservation")
    else:
        if (phase in BEFORE_CONFIRMATION or set(signatures) != parties
                or max(sig["signed_at_s"] for sig in signatures.values()) != confirmed):
            raise ValueError("confirmation must match both signatures for the current terms")
        if scheduled is None or not max(confirmed, opening) <= scheduled < closing:
            raise ValueError("confirmed transaction has no valid scheduled start")
        if due != transaction_deadlines(domain, record)["fulfillment_due_at_s"]:
            raise ValueError("fulfillment deadline must start at the scheduled start")
        if (phase == "confirmed" and started is not None) or (phase in {"executing", "settled"} and started is None):
            raise ValueError("execution timestamp does not match phase")
        if (started is not None and started != scheduled
                or ended is not None and ended < (confirmed if started is None else started)):
            raise ValueError("execution or terminal timestamps out of order")

    if (cause == "offer_expired" and (confirmed is not None or ended != expiry)
            or cause == "start_missed" and (scheduled is None or started is not None or ended != scheduled + 1)
            or cause == "fulfillment_expired" and (started is None or ended != due)
            or cause == "refused" and (confirmed is not None or ended >= expiry)
            or cause == "completed" and (started is None or ended > due)
            or cause in {"no_fault", "deliberate_breach", "unattributed"} and confirmed is None):
        raise ValueError("terminal cause does not match the applicable lifecycle deadline")
    if ended is not None and (
        confirmed is None and cause != "offer_expired" and ended >= expiry
        or confirmed is not None and started is None and cause != "start_missed" and ended > scheduled
        or started is not None and (ended > due or ended == due and cause in {"withdrawn", "deliberate_breach"})
    ):
        raise ValueError("terminal cause occurs outside its active deadline window")

    reservations = unique_records(record["reservations"], "reservation_ref")
    if any(row["kind"] not in protocol["reservation_rules"][record["kind"]] for row in reservations.values()):
        raise ValueError("reservation resource kind is not permitted for this transaction")
    if confirmed is not None:
        requirements = {
            "borrow": ("deposit_stones", "borrower"),
            "trade": ("price_stones", "buyer"),
            "commission": ("fee_stones", "client"),
        }
        funds = [row for row in reservations.values() if row["kind"] == "spirit_stones"]
        if record["kind"] in requirements:
            amount_key, payer = requirements[record["kind"]]
            total = record["terms"][amount_key]
            expected = [(roles[payer], total)] if total else []
        else:
            expected = []
        if [(row["controller_ref"], row["quantity"]) for row in funds] != expected:
            raise ValueError("escrow must match the immutable paying role and signed amount")
        if record["kind"] == "trade":
            goods = [(row["controller_ref"], row["resource_ref"], row["quantity"])
                     for row in reservations.values() if row["kind"] == "cultivation_material"]
            if goods != [(roles["seller"], record["terms"]["item_ref"], record["terms"]["quantity"])]:
                raise ValueError("trade must reserve the seller's signed lot and quantity")
    if confirmed is not None and record["kind"] == "borrow":
        furnace = [r for r in reservations.values() if r["kind"] == "furnace"]
        if (len(furnace) != 1 or furnace[0]["controller_ref"] != roles["borrower"]
                or furnace[0]["resource_ref"] != record["terms"]["item_ref"]):
            raise ValueError("confirmed borrow requires the signed furnace reservation for the borrower")
    for row in reservations.values():
        start = instant(row["start_s"])
        end = row["until_s"]
        reserved = instant(row["reserved_at_s"])
        if (row["controller_ref"] not in parties or confirmed is None or reserved != confirmed or start < reserved
                or end is not None and instant(end) <= start):
            raise ValueError("reservation must be recorded at confirmation for a party and a valid interval")
        if row["kind"] == "furnace" and (row["quantity"] != 1 or start != scheduled or end != due):
            raise ValueError("furnace right must match the exclusive fulfillment window")
        if row["kind"] != "furnace" and (start != confirmed or end is not None):
            raise ValueError("escrow and material holds are effective at confirmation until terminal disposition")
        expected_status = "held"
        if phase in TERMINAL:
            matrix = protocol["terminal_reservation_disposition"]
            expected_status = (matrix["completed"][record["kind"]][row["kind"]] if cause == "completed"
                               else matrix["other_outcomes"])
        if row["status"] != expected_status:
            raise ValueError("reservation disposition does not match the transaction outcome")


def furnace_use_effective(transaction, actor_ref, resource_ref, at_s):
    now = instant(at_s)
    return (transaction["kind"] == "borrow" and transaction["phase"] == "executing"
            and transaction["started_at_s"] is not None and transaction["started_at_s"] <= now
            and any(row["kind"] == "furnace" and row["controller_ref"] == actor_ref
                    and row["resource_ref"] == resource_ref and row["status"] == "held"
                    and row["start_s"] <= now < row["until_s"] for row in transaction["reservations"]))


def terminal_causes(protocol, phase, event):
    causes = protocol["terminal_event_causes"].get(event, ())
    return {causes[phase]} if isinstance(causes, dict) and phase in causes else set(causes)


def check_transaction_actor(protocol, transaction, event, template, actor_ref):
    roles = transaction["roles"]
    rules = protocol["authorization_by_template"]
    role = rules.get(template, rules.get(event, rules["default"]))
    if event == "offer":
        role = protocol["kind_roles"][transaction["kind"]]["originator"]
    if role == "opposite_current_author":
        permitted = set(roles.values()) - {transaction["offer_author_ref"]}
    else:
        permitted = set(roles.values()) if role == "party" else {roles.get(role)}
    if actor_ref is None or actor_ref not in permitted:
        raise ValueError("actor is not the authorized transaction role")


def validate_transition(domain, before, after, event, template, at_s, *, actor_ref=None):
    protocol = domain["transaction_protocol"]
    at = instant(at_s)
    validate_transaction(domain, before)
    validate_transaction(domain, after)
    old, new = before["phase"], after["phase"]
    if next_phase(protocol, old, event) != new:
        raise ValueError("transition does not produce the given phase")
    if any(before[key] != after[key] for key in ("transaction_ref", "kind", "roles",
                                               "created_at_s", "linked_transaction_ref")):
        raise ValueError("transaction identity, kind and roles never change")
    if template is None:
        if event not in protocol["system_events"] or actor_ref is not None:
            raise ValueError("event requires its bound action template")
    else:
        if (template not in protocol["command_events"].get(event, ())
                or old not in protocol["accepted_source_phases"].get(template, ())):
            raise ValueError("action is not bound to this event and source phase")
        action = domain["action_templates"][template]
        if action["transaction_kind"] not in {"*", before["kind"]}:
            raise ValueError("action is not bound to this transaction kind")
        check_transaction_actor(protocol, before, event, template, actor_ref)

    if at < max(before[k] for k in ("offer_issued_at_s", "confirmed_at_s", "started_at_s") if before[k] is not None):
        raise ValueError("transition cannot be backdated")
    if event != "counter":
        for key in ("terms_version", "terms", "offer_author_ref", "offer_issued_at_s", "offer_expires_at_s",
                    "start_not_before_s", "start_before_s"):
            if before[key] != after[key]:
                raise ValueError("terms and revision can only change on counteroffer")
    if event != "confirm":
        if any(before[k] != after[k] for k in ("confirmed_at_s", "scheduled_start_at_s", "fulfillment_due_at_s")):
            raise ValueError("only confirmation can set the execution schedule")
        if event != "counter" and before["signatures"] != after["signatures"]:
            raise ValueError("only counteroffer or confirmation changes signatures")
    if event != "start" and before["started_at_s"] != after["started_at_s"]:
        raise ValueError("only start can record actual execution")
    if template is not None and old in BEFORE_CONFIRMATION and at >= before["offer_expires_at_s"]:
        raise ValueError("offer window has expired")
    if old == "confirmed" and event != "expire" and at > before["scheduled_start_at_s"]:
        raise ValueError("scheduled start has been missed")
    if event == "counter":
        if (after["offer_author_ref"] != actor_ref or after["terms_version"] != before["terms_version"] + 1
                or after["offer_issued_at_s"] != at):
            raise ValueError("counteroffer must replace the current signed revision")
    if event == "confirm":
        if (after["confirmed_at_s"] != at or any(sig not in after["signatures"] for sig in before["signatures"])):
            raise ValueError("confirmation timestamp or original signature was not preserved")
    if event == "start" and (before["scheduled_start_at_s"] != at or after["started_at_s"] != at):
        raise ValueError("start is outside the scheduled tick")
    if old == "executing" and at > before["fulfillment_due_at_s"]:
        raise ValueError("action is after the fulfillment deadline")
    if template is not None and old == "executing" and at == before["fulfillment_due_at_s"]:
        raise ValueError("manual action needs an open fulfillment window")
    if event == "complete_due" and at != before["fulfillment_due_at_s"]:
        raise ValueError("scheduled completion must occur at the fulfillment tick")
    if new in TERMINAL and (after["outcome_cause"] not in terminal_causes(protocol, old, event)
                            or after["terminal_at_s"] != at):
        raise ValueError("terminal reason or timestamp does not match the event")
    if event != "confirm":
        prior = unique_records(before["reservations"], "reservation_ref")
        updated = unique_records(after["reservations"], "reservation_ref")
        if prior.keys() != updated.keys():
            raise ValueError("stored reservations cannot be replaced by transition")
        for ref, row in prior.items():
            if any(value != updated[ref].get(k) for k, value in row.items()
                   if new not in TERMINAL or k != "status"):
                raise ValueError("reservation allocation cannot change during transition")


def validate_command_transition(domain, action, before, after, at_s, schema=None):
    template, terms = action["template"], action["terms"]
    validate_action_terms(domain, template, terms, schema)
    if (terms.get("transaction_ref") != before["transaction_ref"]
            or terms.get("expected_version") != before["terms_version"]):
        raise ValueError("command does not bind the current transaction version")
    if instant(action["observed_at_s"]) > instant(at_s):
        raise ValueError("command cannot read a future observation")
    event = domain["action_templates"][template]["event"]
    if event == "counter" and (
        terms["kind"] != before["kind"] or terms["revised_terms"] != after["terms"]
        or any(terms[key] != after[key] for key in ("start_not_before_s", "start_before_s"))
        or after["offer_expires_at_s"] != at_s + terms["offer_valid_for_s"]
    ):
        raise ValueError("counteroffer record does not match the new signed terms and timing")
    if template == "commission.deliver" and any(terms[key] != before["terms"][key]
                                               for key in ("item_ref", "quantity")):
        raise ValueError("delivery command must match the signed item and quantity")
    validate_transition(domain, before, after, event, template, at_s, actor_ref=action["actor_ref"])


def validate_person_time(reservations, activities):
    refs = unique_records(reservations, "reservation_ref")
    work = unique_records(activities, "activity_ref")
    occupied = {}
    phases = {
        "scheduled": {"held"}, "running": {"running"}, "completed": {"completed"},
        "failed": {"released"}, "canceled": {"released"},
    }
    by_activity = {ref: [] for ref in work}
    bound_people = set()
    for ref, row in refs.items():
        actor, activity = row["actor_ref"], work.get(row["activity_ref"])
        start, end = instant(row["start_s"]), instant(row["end_s"])
        reserved = instant(row["reserved_at_s"])
        release = row["released_at_s"]
        if (activity is None or activity["transaction_ref"] != row["transaction_ref"]
                or not instant(activity["created_at_s"]) <= reserved <= start < end):
            raise ValueError("time reservation has invalid activity link or interval")
        person = (row["activity_ref"], actor)
        if person in bound_people:
            raise ValueError("an activity can reserve the same actor only once")
        bound_people.add(person)
        if row["status"] not in phases.get(activity["phase"], set()):
            raise ValueError("time reservation status does not match activity")
        if row["status"] in {"released", "completed"}:
            if release is None or not reserved <= instant(release) <= end or release != activity["actual_end_s"]:
                raise ValueError("time release must match the actual activity end")
        elif release is not None:
            raise ValueError("a live reservation cannot carry a release time")
        by_activity[row["activity_ref"]].append(ref)
        effective_end = end if release is None else (
            start if activity["actual_start_s"] is None else max(start, release))
        if start < effective_end:
            occupied.setdefault(actor, []).append((start, effective_end, ref))
    for ref, activity in work.items():
        actual_start, actual_end = activity["actual_start_s"], activity["actual_end_s"]
        phase, cause = activity["phase"], activity["outcome_cause"]
        if (not by_activity[ref] or len(set(activity["time_reservation_refs"])) != len(activity["time_reservation_refs"])
                or set(by_activity[ref]) != set(activity["time_reservation_refs"])):
            raise ValueError("activity reservations must match both ways")
        if phase in {"scheduled", "running"}:
            if actual_end is not None or cause is not None or (phase == "running") != (actual_start is not None):
                raise ValueError("live activity has invalid start or end state")
        elif (actual_end is None or cause not in {"completed", "withdrawn", "no_fault", "unattributed",
                                                  "start_missed", "fulfillment_expired", "deliberate_breach"}
                or (phase == "completed") != (cause == "completed")
                or (phase == "canceled") != (cause == "withdrawn")
                or phase == "completed" and actual_start is None):
            raise ValueError("activity end phase and outcome are inconsistent")
        if cause == "start_missed":
            start = min(refs[key]["start_s"] for key in by_activity[ref])
            if actual_start is not None or actual_end != start + 1:
                raise ValueError("missed activity start must be recorded on the next tick")
        if actual_start is not None:
            instant(actual_start)
            if any(refs[key]["start_s"] != actual_start for key in by_activity[ref]):
                raise ValueError("actual start must match every scheduled participant")
            if actual_end is not None and instant(actual_end) < actual_start:
                raise ValueError("activity end cannot precede its start")
    for intervals in occupied.values():
        intervals.sort()
        for (_, end, _), (start, _, _) in zip(intervals, intervals[1:]):
            if end > start:
                raise ValueError("person time conflict between activities")


def validate_world_event(domain, event, *, transaction=None, activity=None, activity_reservations=(),
                         resources_before=None, resources_after=None, ownership=None):
    protocol = domain["transaction_protocol"]
    boundary = domain["event_boundary"]
    at = instant(event["at_s"])
    template, actor, command = (event[key] for key in ("action_template", "actor_ref", "command_id"))
    detail = event["transaction_event"]
    effect = event["effect"]
    if template is not None:
        action = domain["action_templates"].get(template)
        if (action is None or not command or not actor or effect not in action["effect"]
                or action["event"] != (None if detail is None else detail["event"])):
            raise ValueError("authority command, action template and effect must match their event binding")
    elif detail is None and (command is not None or effect != boundary["activity_result_effect"]):
        raise ValueError("standalone authority event must bind a command or an actual end of activity")
    if event["resource_deltas"] and effect not in boundary["resource_delta_effects"]:
        raise ValueError("authority effect does not allow resource deltas")

    delta_keys = set()
    for row in event["resource_deltas"]:
        key = (row["resource_ref"], row["account_ref"], row["bucket"])
        amount = row["quantity_delta"]
        if row["kind"] not in domain["resources"] or key in delta_keys or type(amount) not in (int, float):
            raise ValueError("authority resource delta must have one registered account and bucket")
        if not amount or instant(abs(amount)) != abs(amount):
            raise ValueError("authority resource delta requires a nonzero integer quantity")
        delta_keys.add(key)
    if detail is not None:
        name, before, after = detail["event"], detail["before_phase"], detail["after_phase"]
        phase_rows = [row for row in protocol["transitions"] if (row["phase"], row["event"]) == (before, name)]
        if phase_rows:
            expected = phase_rows[0]
            if (after != expected["next_phase"] or event["effect"] not in expected["effects"]
                    or (after in TERMINAL and detail["outcome_cause"] not in terminal_causes(protocol, before, name))
                    or (after not in TERMINAL and detail["outcome_cause"] is not None)):
                raise ValueError("authority event has mismatched transition, effect or cause")
        elif not (name == "offer" and before is None and after == protocol["initial"] and event["effect"] == "record_offer"
                  or name == "remedy_offer" and before in {"failed", "canceled"} and after == before
                     and event["effect"] == "record_remedy_offer"):
            raise ValueError("unbound authority event")
        elif detail["outcome_cause"] is not None:
            raise ValueError("non-settlement event cannot assign an outcome cause")
        if (transaction is None or event["transaction_ref"] != transaction["transaction_ref"]
                or after != transaction["phase"]
                or (name != "remedy_offer" and detail["outcome_cause"] != transaction["outcome_cause"])):
            raise ValueError("transaction event must bind its authoritative transaction snapshot")
        validate_transaction(domain, transaction)
        if (name == "remedy_offer" and at < transaction["terminal_at_s"]
                or name != "remedy_offer" and after in TERMINAL and at != transaction["terminal_at_s"]):
            raise ValueError("authority event time does not match settlement")
        if after in TERMINAL and name != "remedy_offer":
            if transaction["started_at_s"] is not None:
                expected_before = "executing"
            elif transaction["confirmed_at_s"] is not None:
                expected_before = "confirmed"
            else:
                expected_before = "offered" if transaction["terms_version"] == 1 else "negotiating"
            if before != expected_before:
                raise ValueError("authority event source phase disagrees with the transaction history")
        if (name == "complete_due" and at != transaction["fulfillment_due_at_s"]
                or name == "settle" and at >= transaction["fulfillment_due_at_s"]):
            raise ValueError("authority settlement time does not match its fulfillment window")
        timing_fields = {"offer":"offer_issued_at_s", "counter":"offer_issued_at_s",
                         "confirm":"confirmed_at_s", "start":"started_at_s"}
        if name in timing_fields and at != transaction[timing_fields[name]]:
            raise ValueError("authority event time does not match its lifecycle timestamp")
        if name in protocol["system_events"]:
            if any(value is not None for value in (template, actor, command)):
                raise ValueError("system event cannot claim a command or actor")
        else:
            if not command or template not in protocol["command_events"].get(name, ()):
                raise ValueError("authority event requires its bound action and command")
            kind = domain["action_templates"][template]["transaction_kind"]
            if kind not in {"*", transaction["kind"]}:
                raise ValueError("authority command belongs to a different transaction kind")
            if name == "counter":
                if actor != transaction["offer_author_ref"]:
                    raise ValueError("counter event actor is not the new offer author")
            else:
                check_transaction_actor(protocol, transaction, name, template, actor)
        posting_effect = protocol["ledger_posting"]["transition_effects"].get(name)
        if posting_effect is not None:
            if effect != posting_effect:
                raise ValueError("transaction requires its canonical ledger posting effect")
            validate_transaction_postings(protocol["ledger_posting"], event, transaction,
                                          resources_before, resources_after, ownership,
                                          domain["resource_ownership"])
        if after in TERMINAL and name != "remedy_offer":
            if (transaction["kind"] == "cooperation" and transaction["confirmed_at_s"] is not None):
                validate_cooperation_outcome_context(domain, transaction, activity, activity_reservations,
                                                     event.get("activity_ref"))
    elif event["transaction_ref"] is not None:
        raise ValueError("transaction effect lacks its protocol event")

    participants = set()
    if effect == boundary["activity_result_effect"]:
        if resources_before is not None or resources_after is not None:
            raise ValueError("activity end cannot submit resource snapshots")
        if (activity is None or event.get("activity_ref") != activity["activity_ref"]
                or at != activity["actual_end_s"] or activity["phase"] not in {"completed", "failed", "canceled"}):
            raise ValueError("activity result is not bound to an actual end")
        linked = activity["transaction_ref"]
        if linked is not None and (transaction is None or transaction["transaction_ref"] != linked):
            raise ValueError("linked activity result requires its authoritative transaction")
        cooperation_kind = domain["person_time"]["activity_kind_by_transaction"]["cooperation"]
        if activity["kind"] == cooperation_kind or (linked is not None and transaction["kind"] == "cooperation"):
            validate_cooperation_outcome_context(domain, transaction, activity, activity_reservations,
                                                 event["activity_ref"])
        else:
            validate_person_time(activity_reservations, [activity])
        participants = {row["actor_ref"] for row in activity_reservations}
        if actor is not None and actor not in participants:
            raise ValueError("activity outcome actor is not a booked participant")

    recipients = set()
    for disclosure in event["disclosures"]:
        who, kind, payload = (disclosure[k] for k in ("recipient_ref", "kind", "payload"))
        if instant(disclosure["observed_at_s"]) < at or kind not in boundary["personal_payloads"]:
            raise ValueError("disclosure is premature or unsupported")
        # Multiple disclosures may reach the same observer, but a delivered payload is recorded only once.
        keys = {
            "own_resource_delta": {"resource_ref", "kind", "bucket", "quantity_delta"},
            "activity_result": {"subject_ref", "phase", "cause", "firsthand"},
            "transaction_result": {"subject_ref", "phase", "cause", "firsthand"},
            "claim": {"subject_ref", "claim_key", "claim_value"},
        }
        if not isinstance(payload, dict) or set(payload) != keys[kind]:
            raise ValueError("personal payload fields do not match their disclosure kind")
        subject = payload["subject_ref"] if kind in {"activity_result", "transaction_result"} else digest_json(payload)
        identity = (who, kind, subject)
        if identity in recipients:
            raise ValueError("duplicate personal disclosure")
        recipients.add(identity)
        if kind == "own_resource_delta":
            if not any(delta["account_ref"] == who and all(delta[k] == v for k, v in payload.items())
                       for delta in event["resource_deltas"]):
                raise ValueError("cannot disclose another actor's authoritative resource delta as one's own")
        elif kind == "transaction_result":
            if (transaction is None or transaction["transaction_ref"] != event["transaction_ref"]
                    or who not in transaction["roles"].values()
                    or payload["subject_ref"] != event["transaction_ref"]
                    or detail is None or (payload["phase"], payload["cause"]) !=
                    (detail["after_phase"], detail["outcome_cause"]) or detail["after_phase"] not in TERMINAL
                    or (transaction["phase"],transaction["outcome_cause"],transaction["terminal_at_s"]) !=
                    (payload["phase"],payload["cause"],at)
                    or effect != boundary["transaction_result_effect"].get(detail["event"])
                    or type(payload["firsthand"]) is not bool):
                raise ValueError("transaction result is not bound to a participant and terminal event")
        elif kind == "activity_result":
            if (effect != boundary["activity_result_effect"] or payload["subject_ref"] != activity["activity_ref"]
                    or (payload["phase"], payload["cause"]) != (activity["phase"], activity["outcome_cause"])
                    or type(payload["firsthand"]) is not bool):
                raise ValueError("activity result is not bound to an actual end")
            if who not in participants:
                raise ValueError("activity result is not bound to a booked participant")


def settlement_stock(stocks, ref, kind, owner, quantity):
    row = stocks.get(ref)
    if (row is None or row["kind"] != kind or row["owner_ref"] != owner
            or instant(row["quantity"]) < quantity or kind == "furnace" and row["quantity"] != 1):
        raise ValueError("ledger resource must match its authoritative owner, kind and quantity")
    return row


def validate_transaction_postings(rules, event, transaction, resources_before, resources_after,
                                  ownership, ownership_rules):
    opening = event["transaction_event"]["event"] == "confirm"
    complete = transaction["phase"] == "settled"
    kind, roles, terms = (transaction[key] for key in ("kind", "roles", "terms"))
    matrix = rules["settlement_by_kind"][kind]
    delivery = complete and matrix["material_source_role"] is not None
    incomplete_context = (resources_before is None) != (resources_after is None)
    needs_context = transaction["reservations"] or delivery or event["resource_deltas"]
    if incomplete_context or (needs_context and resources_before is None):
        raise ValueError("ledger posting requires authoritative before and after resources")
    before = unique_records(resources_before or (), "resource_ref")
    after = unique_records(resources_after or (), "resource_ref")
    if resources_before is not None:
        if ownership is None:
            raise ValueError("ledger posting requires the registered ownership context")
        actors, owners = registered_owners(ownership_rules, ownership)
        if not set(roles.values()) <= actors:
            raise ValueError("ledger transaction roles must reference registered actors")
        validate_resource_owners(before, owners)
        validate_resource_owners(after, owners)
        if any(row["account_ref"] not in owners for row in event["resource_deltas"]):
            raise ValueError("ledger posting must use a registered account")
    expected_after = dict(before)
    expected = {}
    for row in transaction["reservations"]:
        ref, owner, resource, quantity = (row[key] for key in ("resource_ref", "controller_ref", "kind", "quantity"))
        stock_owner = roles[matrix["facility_owner_role"]] if resource == "furnace" else owner
        stock = settlement_stock(before, ref, resource, stock_owner, quantity)
        bucket = RESERVATION_BUCKETS[resource]
        expected[ref, owner, resource, bucket] = quantity if opening else -quantity
        if resource == "furnace":
            continue
        if opening or row["status"] == "released":
            expected[ref, owner, resource, "owned"] = -quantity if opening else quantity
        elif resource == "spirit_stones":
            recipient = roles[matrix["funds_recipient_role"]]
            wallets = [entry for entry in before.values() if entry["kind"] == resource and entry["owner_ref"] == recipient]
            if len(wallets) != 1:
                raise ValueError("ledger payment requires one authoritative recipient wallet")
            wallet = wallets[0]
            wallet_ref = wallet["resource_ref"]
            expected[wallet_ref, recipient, resource, "owned"] = quantity
            expected_after[ref] = dict(stock, quantity=stock["quantity"] - quantity)
            expected_after[wallet_ref] = dict(wallet, quantity=instant(instant(wallet["quantity"]) + quantity))

    actual = {(row["resource_ref"], row["account_ref"], row["kind"], row["bucket"]): row["quantity_delta"]
              for row in event["resource_deltas"]}
    if delivery:
        ref, quantity = terms["item_ref"], terms["quantity"]
        resource = "cultivation_material"
        provider, recipient = roles[matrix["material_source_role"]], roles[matrix["material_recipient_role"]]
        stock = settlement_stock(before, ref, resource, provider, quantity)
        if matrix["material_source_bucket"] == "owned":
            expected[ref, provider, resource, "owned"] = -quantity
        if quantity == stock["quantity"]:
            delivered_ref = ref
        else:
            delivered = [key for key in after if key not in before]
            if len(delivered) != 1:
                raise ValueError("partial material delivery requires one new lot for the signed quantity")
            delivered_ref = delivered[0]
            expected_after[ref] = dict(stock, quantity=stock["quantity"] - quantity)
        expected[delivered_ref, recipient, resource, "owned"] = quantity
        expected_after[delivered_ref] = dict(stock, resource_ref=delivered_ref, owner_ref=recipient, quantity=quantity)
    if actual != expected:
        raise ValueError("ledger posting must exactly match all signed debits, credits and releases")
    if after != expected_after:
        raise ValueError("ledger posting does not match the resulting resource ownership or quantity")


def personal_observations(domain, event, recipient, as_of_s, **context):
    validate_world_event(domain, event, **context)
    as_of = instant(as_of_s)
    result = []
    for row in event["disclosures"]:
        if row["recipient_ref"] == recipient and row["observed_at_s"] <= as_of:
            payload = row["payload"]
            eligible = (row["kind"] in {"activity_result", "transaction_result"} and payload["firsthand"]
                        and payload["phase"] != "canceled"
                        and payload["cause"] not in domain["event_boundary"]["no_experience_causes"])
            experience_ref = digest_json((recipient, row["kind"], payload["subject_ref"])) if eligible else None
            result.append(dict(**deepcopy(row), source_event_ref=event["event_ref"],
                               experience_eligible=eligible, experience_ref=experience_ref))
    return result


def validate_cooperation_time(rules, transaction, reservations, activities):
    kind = transaction["kind"]
    role_keys = rules["transactions_requiring_time"][kind]
    expected = {transaction["roles"][role] for role in role_keys}
    scheduled = transaction["scheduled_start_at_s"], transaction["fulfillment_due_at_s"]
    confirmed = transaction["confirmed_at_s"]
    if confirmed is None:
        if reservations:
            raise ValueError("unconfirmed cooperation cannot book person time")
        return
    if (len(reservations) != len(expected) or {row["actor_ref"] for row in reservations} != expected
            or len({row["activity_ref"] for row in reservations}) != 1
            or any((row["start_s"], row["end_s"]) != scheduled for row in reservations)):
        raise ValueError("transaction requires matching person-time reservations for all roles")
    if any(row["reserved_at_s"] != confirmed for row in reservations):
        raise ValueError("cooperation person-time reservations must be recorded at confirmation")
    activity = activities[reservations[0]["activity_ref"]]
    if activity["kind"] != rules["activity_kind_by_transaction"][kind]:
        raise ValueError("cooperation transaction requires its registered activity kind")
    expected_status = {"confirmed": "held", "executing": "running"}.get(transaction["phase"])
    if expected_status and any(row["status"] != expected_status for row in reservations):
        raise ValueError("cooperation activity and transaction execution phases disagree")
    expected_phase = rules["cooperation_fulfillment"]["activity_phase_by_terminal_transaction"].get(
        transaction["phase"])
    if expected_phase and (activity["phase"], activity["actual_start_s"], activity["actual_end_s"],
                           activity["outcome_cause"]) != (expected_phase, transaction["started_at_s"],
                                                          transaction["terminal_at_s"], transaction["outcome_cause"]):
        raise ValueError("cooperation activity outcome must agree with the terminal transaction")


def validate_cooperation_outcome_context(domain, transaction, activity, reservations, activity_ref):
    if (transaction is None or transaction["kind"] != "cooperation" or transaction["phase"] not in TERMINAL
            or transaction["confirmed_at_s"] is None or activity is None
            or activity["transaction_ref"] != transaction["transaction_ref"]
            or (activity_ref is not None and activity_ref != activity["activity_ref"])):
        raise ValueError("cooperation outcome requires matching activity and terminal transaction")
    validate_transaction(domain, transaction)
    validate_person_time(reservations, [activity])
    validate_cooperation_time(domain["person_time"], transaction, reservations,
                              {activity["activity_ref"]: activity})


def registered_owners(rules, world):
    actor_refs = world.get(rules["actor_registry"])
    if not isinstance(actor_refs, list) or any(not isinstance(ref, str) or not ref.strip() for ref in actor_refs):
        raise ValueError("registered actor reference must be nonempty")
    actors = set(actor_refs)
    if len(actors) != len(actor_refs):
        raise ValueError("world actors must be unique")
    owners = set(actors)
    collective = world.get(rules["collective_registry"], [])
    if not isinstance(collective, list):
        raise ValueError("collective owner registry must be an array")
    for row in collective:
        if not isinstance(row, dict) or row.keys() != {"owner_ref", "kind"}:
            raise ValueError("invalid collective owner record")
        ref = row["owner_ref"]
        if (not isinstance(ref, str) or not ref.strip() or ref in owners
                or row["kind"] not in rules["collective_kinds"]):
            raise ValueError("collective owner requires a unique subject reference and registered kind")
        owners.add(ref)
    return actors, owners


def validate_resource_owners(resources, owners):
    for ref, row in resources.items():
        if row["owner_ref"] not in owners or ref in owners:
            raise ValueError("resource requires a registered owner and a distinct resource reference")
    wallet_owners = [row["owner_ref"] for row in resources.values() if row["kind"] == "spirit_stones"]
    if len(set(wallet_owners)) != len(wallet_owners):
        raise ValueError("world requires one spirit-stone wallet per account owner")


def validate_world_state(domain, state):
    """Check relationships between a structurally valid snapshot's records."""
    at = instant(state["at_s"])
    actors, owners = registered_owners(domain["resource_ownership"], state)
    transactions = unique_records(state["transactions"], "transaction_ref")
    resources = unique_records(state["resources"], "resource_ref")
    validate_resource_owners(resources, owners)
    persons = state["person_reservations"]
    validate_person_time(persons, state["activities"])
    activities = {row["activity_ref"]: row for row in state["activities"]}
    persons_by_transaction = {}
    for row in persons:
        tx = row["transaction_ref"]
        if (row["actor_ref"] not in actors or tx is not None and tx not in transactions
                or row["reserved_at_s"] > at
                or row["released_at_s"] is not None and row["released_at_s"] > at
                or row["status"] == "running" and not row["start_s"] <= at < row["end_s"]):
            raise ValueError("world contains an unavailable person or inconsistent activity time")
        if row["status"] == "held" and at > row["start_s"]:
            raise ValueError("held activity has missed its scheduled start")
        if tx is not None:
            persons_by_transaction.setdefault(tx, []).append(row)

    asset_holds, used_ids = {}, set()
    time_rules = domain["person_time"]
    for ref, transaction in transactions.items():
        validate_transaction(domain, transaction)
        roles = transaction["roles"]
        if (not set(roles.values()) <= actors or
                any(transaction[k] is not None and transaction[k] > at
                    for k in ("offer_issued_at_s", "confirmed_at_s", "started_at_s", "terminal_at_s"))):
            raise ValueError("transaction refers to an invalid world actor or future event")
        phase = transaction["phase"]
        if (phase in BEFORE_CONFIRMATION and at >= transaction["offer_expires_at_s"]
                or phase == "confirmed" and at > transaction["scheduled_start_at_s"]
                or phase == "executing" and at >= transaction["fulfillment_due_at_s"]):
            raise ValueError("world snapshot contains an unprocessed transaction deadline")
        linked = persons_by_transaction.get(ref, ())
        if phase in TERMINAL and any(row["status"] in {"held", "running"} for row in linked):
            raise ValueError("terminal transaction cannot hold a person's time")
        if transaction["kind"] in time_rules["transactions_requiring_time"]:
            validate_cooperation_time(time_rules, transaction, linked, activities)
        for row in transaction["reservations"]:
            key = row["reservation_ref"]
            stock = resources.get(row["resource_ref"])
            if key in used_ids or stock is None or row["kind"] != stock["kind"]:
                raise ValueError("asset reservation has duplicate identity or missing resource")
            used_ids.add(key)
            if row["kind"] == "spirit_stones" and row["controller_ref"] != stock["owner_ref"]:
                raise ValueError("escrow must refer to the paying role's ledger account")
            if row["status"] == "held":
                if row["kind"] == "furnace" and transaction["kind"] == "borrow" and stock["owner_ref"] != roles["lender"]:
                    raise ValueError("the registered lender must own the reserved furnace")
                if row["kind"] == "cultivation_material" and row["controller_ref"] != stock["owner_ref"]:
                    raise ValueError("material hold must be assigned by the owner")
                asset_holds.setdefault(row["resource_ref"], []).append(row)
    for key, rows in asset_holds.items():
        stock = resources[key]
        if stock["kind"] == "furnace":
            ordered = sorted(rows, key=lambda row: (row["start_s"], row["until_s"]))
            if any(a["until_s"] > b["start_s"] for a, b in zip(ordered, ordered[1:])):
                raise ValueError("exclusive furnace rights conflict")
        elif sum(row["quantity"] for row in rows) > stock["quantity"]:
            raise ValueError("asset reservations exceed owned quantity")


def candidate_harm_inputs(action, *, participant_refs, visible_actor_refs):
    """Translate the visible impact declared on this candidate, without importing results."""
    if "third_party_impact" not in action:
        return {}
    impact = action["third_party_impact"]
    if not isinstance(impact, dict) or set(impact) != {"affected_nonparticipant_refs", "severity"}:
        raise ValueError("candidate impact does not match the action schema")
    refs, severity = impact["affected_nonparticipant_refs"], impact["severity"]
    if (not isinstance(refs, list) or any(type(ref) is not str or not ref for ref in refs)
            or len(set(refs)) != len(refs) or set(refs) & (set(participant_refs) | {action["actor_ref"]})
            or not set(refs) <= set(visible_actor_refs)):
        raise ValueError("candidate impact must refer to known nonparticipants")
    if severity is not None and (type(severity) not in (float, int) or not 0 <= severity <= 1
                                 or severity > 0 and not refs):
        raise ValueError("positive harm requires a bound visible nonparticipant")
    return {"transferred_harm": severity}
