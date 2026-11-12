"""Uniform P1 world journal validation and indexed reference extraction."""

from .organization import validate_basis, validate_event_payload
from .versioning import digest_json
from .transaction_ledger import remedy_postings
from .world_ledger import WorldLedger, reference, whole
from .world_semantics import validate_person_time, validate_transition, validate_world_event


EVENT_SCHEMA = "npc-authority-event/2"
ACTIVITY_EFFECTS = {
    "time_advanced": {"advance_time"},
    "activity_started": {"schedule_work", "schedule_travel"},
    "activity_ended": {"activity_ended"},
}


def _resource_event(data, owners, actors, sites, kinds):
    fields = {"operations", "postings", "before", "after", "supply_delta"}
    if (not isinstance(data, dict) or data.keys() != fields or not isinstance(data["before"], dict)
            or not isinstance(data["after"], dict) or data["before"].keys() != data["after"].keys()):
        raise ValueError("invalid resource event payload")
    try:
        ledger = WorldLedger((row for row in data["before"].values() if row is not None), owners, sites, kinds)
        _, _, replayed = ledger.plan(data["operations"])
        if digest_json(replayed) != digest_json(data):
            raise ValueError("ordered resource evidence does not match the replayed postings and supply")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("resource event has invalid ordered stock evidence") from error
    participants = {row["account_ref"] for row in replayed["postings"]}
    return sorted(participants & actors), sorted(replayed["before"])


def validate_authority_event(domain, event, *, actors, owners, sites, identity, activity=None, booking=None):
    fields = {"schema_version", "event_ref", "sequence", "at_s", "kind", "actor_refs", "resource_refs", "source",
              "result", "data"}
    if (not isinstance(event, dict) or not fields <= event.keys() <= fields | {"organization_basis"}
            or event["schema_version"] != EVENT_SCHEMA
            or event["result"] != "applied" or any(event[key] != value for key, value in identity.items())):
        raise ValueError("invalid authority event envelope, sequence or time")
    whole(event["sequence"], minimum=1)
    whole(event["at_s"])
    if type(event["sequence"]) is not int or not reference(event["event_ref"]):
        raise ValueError("invalid authority event identity")
    source = event["source"]
    if (not isinstance(source, dict) or source.keys() != {"kind", "ref"}
            or source["kind"] not in ("actor_command", "authority_command", "scheduled") or not reference(source["ref"])):
        raise ValueError("invalid authority event source")
    kind, data = event["kind"], event["data"]
    if not isinstance(kind, str):
        raise ValueError("invalid authority event type")
    if "organization_basis" in event:
        if kind != "activity_started" or not isinstance(data, dict) or data.get("action_template") != "knowledge.research":
            raise ValueError("organization evidence must bind a research start")
        validate_basis(event["organization_basis"])
    if kind in ACTIVITY_EFFECTS:
        fields = {"event_ref", "sequence", "at_s", "effect", "command_id", "actor_ref", "action_template",
                  "transaction_ref", "transaction_event", "activity_ref", "resource_deltas", "consequences", "disclosures"}
        extras = {"until_s"} if kind == "time_advanced" else {"activity_state", "person_reservation"}
        if (not isinstance(data, dict) or data.keys() != fields | extras or
                any(data[key] != value for key, value in identity.items()) or data["effect"] not in ACTIVITY_EFFECTS[kind]
                or data["resource_deltas"] or data["consequences"]):
            raise ValueError("invalid ordinary activity authority payload")
        if kind == "time_advanced":
            if whole(data["until_s"]) <= event["at_s"]:
                raise ValueError("wait event requires a strictly later target")
        else:
            if (not isinstance(data["activity_state"], dict) or not isinstance(data["person_reservation"], dict)
                    or activity is not None and activity != data["activity_state"]
                    or booking is not None and booking != data["person_reservation"]):
                raise ValueError("activity payload disagrees with authoritative state")
            activity, booking = data["activity_state"], data["person_reservation"]
            try:
                validate_person_time([booking], [activity])
            except (KeyError, TypeError) as error:
                raise ValueError("invalid activity or reservation evidence") from error
        frozen_payload = {key: value for key, value in data.items() if key in fields}
        validate_world_event(domain, frozen_payload, activity=activity,
                             activity_reservations=[booking] if booking is not None else ())
        if kind == "activity_ended":
            expected_sources = {
                "completed": {"kind": "scheduled", "ref": f"complete:{activity['activity_ref']}"},
                "no_fault": {"kind": "scheduled", "ref": f"lifespan:{booking['actor_ref']}"},
            }
            cause = activity["outcome_cause"]
            if (cause == "withdrawn" and source["kind"] != "actor_command"
                    or cause != "withdrawn" and source != expected_sources.get(cause)):
                raise ValueError("activity ending requires a booked actor and an authorized source")
            parties = [booking["actor_ref"]]
        elif (source != {"kind": "actor_command", "ref": data["command_id"]}
              or kind == "activity_started" and (activity is None or booking is None
              or activity["activity_ref"] != data["activity_ref"] or booking["actor_ref"] != data["actor_ref"]
              or activity["actual_start_s"] != event["at_s"])):
            raise ValueError("activity start source, participant or time disagrees")
        else:
            parties = [data["actor_ref"]]
        resources = []
    elif kind == "transaction_transition":
        fields = {"event", "before", "transaction", "activity", "bookings", "resources_before", "resources_after"}
        if not isinstance(data, dict) or data.keys() != fields:
            raise ValueError("invalid transaction authority payload")
        frozen, record = data["event"], data["transaction"]
        if (not isinstance(frozen, dict) or any(frozen.get(key) != value for key, value in identity.items())
                or not isinstance(record, dict) or frozen.get("transaction_ref") != record.get("transaction_ref")):
            raise ValueError("transaction event does not bind its journal identity")
        detail = frozen["transaction_event"]
        if (source["kind"] == "actor_command" and source["ref"] != frozen["command_id"]
                or source["kind"] == "scheduled" and frozen["command_id"] is not None
                or source["kind"] not in {"actor_command", "scheduled"}):
            raise ValueError("transaction event does not bind its command source")
        if data["before"] is not None:
            if detail["before_phase"] != data["before"]["phase"]:
                raise ValueError("transaction source phase differs from prior record")
            validate_transition(domain, data["before"], record, detail["event"], frozen["action_template"],
                                event["at_s"], actor_ref=frozen["actor_ref"])
        elif detail["event"] != "offer":
            raise ValueError("transaction transition requires a prior record")
        parties = sorted(record["roles"].values())
        postings = frozen["resource_deltas"]
        posting_event = detail["event"] in domain["transaction_protocol"]["ledger_posting"]["transition_effects"]
        if not posting_event and (postings or data["resources_before"] or data["resources_after"]):
            raise ValueError("non-ledger transaction event cannot modify resources")
        if data["activity"] is not None:
            validate_person_time(data["bookings"], [data["activity"]])
            if sorted(row["actor_ref"] for row in data["bookings"]) != parties:
                raise ValueError("transaction booking does not bind its parties")
        elif data["bookings"]:
            raise ValueError("transaction bookings require an activity")
        if any(stock["site_ref"] is not None and stock["site_ref"] not in sites
               for stock in [*data["resources_before"], *data["resources_after"]]):
            raise ValueError("transaction resources must bind registered sites")
        context = dict(transaction=record, activity=data["activity"], activity_reservations=data["bookings"])
        if posting_event:
            # Runtime ownership is available here, including collectives already registered by the world.
            ownership = {"actor_refs": sorted(actors), "collective_owners": [
                {"owner_ref": ref, "kind": "organization"} for ref in sorted(owners - actors)]}
            context.update(resources_before=data["resources_before"], resources_after=data["resources_after"],
                           ownership=ownership)
        validate_world_event(domain, frozen, **context)
        if any(row["recipient_ref"] not in parties for row in frozen["disclosures"]):
            raise ValueError("transaction disclosure requires a party")
        resources = sorted({row["resource_ref"] for row in postings})
    elif kind == "transaction_note":
        fields = {"transaction_ref", "actor_ref", "roles", "terms_version", "operation", "details", "command_id"}
        if (not isinstance(data, dict) or data.keys() != fields or not reference(data["transaction_ref"])
                or not isinstance(data["roles"], dict) or len(data["roles"]) != 2
                or len(set(data["roles"].values())) != 2 or not isinstance(data["details"], dict)
                or data["operation"] not in {"contribution", "dispute_opened", "remedy_proposed", "dispute_closed",
                                             "remedy_accepted", "remedy_rejected", "remedy_withdrawn", "remedy_expired"}):
            raise ValueError("invalid transaction note evidence")
        whole(data["terms_version"], minimum=1)
        parties = sorted(data["roles"].values())
        scheduled = data["operation"] == "remedy_expired"
        if (scheduled and (source["kind"] != "scheduled" or data["actor_ref"] is not None or data["command_id"] is not None)
                or not scheduled and (source["kind"] != "actor_command" or data["actor_ref"] not in parties
                                      or data["command_id"] != source["ref"])):
            raise ValueError("invalid transaction note authority")
        details = data["details"]
        states = {"remedy_proposed": "held", "remedy_accepted": "paid", "remedy_rejected": "rejected",
                  "remedy_withdrawn": "withdrawn", "remedy_expired": "expired"}
        postings = details.get("escrow_postings", [])
        if data["operation"] in states:
            proposal = details.get("proposal")
            if not isinstance(proposal, dict):
                raise ValueError("compensation note must bind a proposal")
            whole(proposal.get("stones"), minimum=1)
            paid = data["operation"] == "remedy_accepted"
            if paid != reference(details.get("payment_event_ref")):
                raise ValueError("paid compensation note must bind a payment event")
            if (proposal["status"] != states[data["operation"]] or proposal["payer"] not in parties
                    or postings != remedy_postings(proposal)):
                raise ValueError("compensation note does not bind escrow postings")
            if scheduled and (proposal["expires_at_s"] != event["at_s"] or source["ref"] !=
                              f"{data['transaction_ref']}:remedy_deadline:{proposal['proposal_version']}"):
                raise ValueError("compensation note has an invalid deadline")
        elif postings:
            raise ValueError("transaction note cannot change escrow")
        resources = sorted({row["resource_ref"] for row in postings})
    elif kind == "lifespan_expired":
        if (not isinstance(data, dict) or data.keys() != {"actor_ref", "lifespan_end_s"}
                or source != {"kind": "scheduled", "ref": f"lifespan:{data['actor_ref']}"}
                or whole(data["lifespan_end_s"]) != event["at_s"]):
            raise ValueError("lifespan result does not match its scheduled actor or time")
        parties, resources = [data["actor_ref"]], []
    elif kind == "investigation_result":
        fields = {"actor_ref", "recipient_ref", "subject_ref", "site_ref", "command_id", "outcome",
                  "action_template", "effect"}
        template = "knowledge.investigate"
        if (not isinstance(data, dict) or data.keys() != fields
                or data["action_template"] != template or data["effect"] != "record_observed_evidence"
                or data["effect"] not in domain["action_templates"][template]["effect"]
                or not all(map(reference, (data["actor_ref"], data["subject_ref"], data["site_ref"], data["command_id"])))
                or data["recipient_ref"] != data["actor_ref"] or data["site_ref"] not in sites
                or data["outcome"] not in ("verified", "not_verified")
                or source != {"kind": "actor_command", "ref": data["command_id"]}):
            raise ValueError("investigation result must bind its authorized observer and source command")
        parties, resources = [data["actor_ref"]], []
    elif kind == "organization_changed":
        parties, resources = validate_event_payload(data, source), []
    elif kind == "resource_changed":
        if source["kind"] not in ("authority_command", "scheduled"):
            raise ValueError("invalid resource command source")
        parties, resources = _resource_event(data, owners, actors, sites, domain["resources"])
    elif kind == "authority_action":
        fields = {"actor_ref", "command_id", "action_template", "terms", "outcome", "details"}
        allowed_templates = {"authority.negotiate", "authority.allocate", "authority.appeal",
                             "authority.propose_remedy", "trade.inquire"}
        if (not isinstance(data, dict) or data.keys() != fields
                or not reference(data["actor_ref"]) or not reference(data["command_id"])
                or data["action_template"] not in allowed_templates
                or not isinstance(data["terms"], dict) or not isinstance(data["outcome"], str)
                or not data["outcome"].strip() or not isinstance(data["details"], dict)
                or source != {"kind": "actor_command", "ref": data["command_id"]}):
            raise ValueError("invalid authority action payload")
        involved = {data["actor_ref"]}
        terms = data["terms"]
        for key in ("counterparty_ref", "cost_bearer_ref", "recipient_ref"):
            if key in terms:
                if not reference(terms[key]) or terms[key] not in actors:
                    raise ValueError("authority action names an unregistered participant")
                involved.add(terms[key])
        if data["action_template"] == "authority.allocate":
            allocations = terms.get("allocations", {})
            if not isinstance(allocations, dict) or not allocations:
                raise ValueError("authority allocation requires recipient map")
            for target_actor in allocations:
                if not reference(target_actor) or target_actor not in actors:
                    raise ValueError("authority allocation names an unregistered recipient")
                involved.add(target_actor)
        parties = sorted(involved)
        resources = sorted(data["details"].get("resource_refs", ()))
    else:
        raise ValueError("unknown authority event type")
    if any(not reference(ref) or ref not in actors for ref in parties):
        raise ValueError("authority event names an unregistered participant")
    if event["actor_refs"] != parties or event["resource_refs"] != resources:
        raise ValueError("authority event reference index differs from its payload")
    return event
