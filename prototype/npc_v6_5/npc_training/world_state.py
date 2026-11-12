"""Structural and cross-record validation for P1 authority snapshots."""

from .transaction_actions import REMEDY_VALID_FOR_S
from .transaction_ledger import protection
from .transactions import deadline, job_ref, remedy_job_ref
from .world_ledger import WorldLedger, reference, whole
from .world_schedule import EVENT_TYPES, LIVE, TERMINAL as JOB_TERMINAL, validate_parameters
from .world_semantics import TERMINAL, registered_owners, unique_records, validate_world_state


ACTOR_SCHEMA = "npc-actor-state/1"
SNAPSHOT_SCHEMA = "npc-world-runtime/2"
ACTOR_FIELDS = {"schema_version", "actor_ref", "site_ref", "initial_age_s", "age_s", "remaining_lifespan_s",
                "lifespan_end_s", "alive", "practice_s", "research_s", "extensions"}


def validate_actor_state(actor, at_s, sites):
    whole(at_s)
    if (not isinstance(actor, dict) or actor.keys() != ACTOR_FIELDS or actor["schema_version"] != ACTOR_SCHEMA
            or not reference(actor["actor_ref"]) or not reference(actor["site_ref"]) or actor["site_ref"] not in sites):
        raise ValueError("invalid actor structure, reference or site")
    initial, end = whole(actor["initial_age_s"]), whole(actor["lifespan_end_s"])
    whole(initial + end)
    if (type(actor["alive"]) is not bool or actor["alive"] != (at_s < end)
            or whole(actor["age_s"]) != initial + min(at_s, end)
            or whole(actor["remaining_lifespan_s"]) != max(0, end - at_s)):
        raise ValueError("actor age, lifespan and alive state disagree")
    if not isinstance(actor["research_s"], dict) or not all(map(reference, actor["research_s"])):
        raise ValueError("invalid research progress references")
    progress = whole(actor["practice_s"]) + sum(whole(value) for value in actor["research_s"].values())
    if progress > min(at_s, end):
        raise ValueError("actor progress exceeds lived simulation time")
    extensions = actor["extensions"]
    if not isinstance(extensions, dict) or extensions.keys() - {"realm", "cultivation", "injuries", "death_cause"}:
        raise ValueError("invalid actor state extension fields")
    if ("realm" in extensions and not reference(extensions["realm"])
            or "death_cause" in extensions and (actor["alive"] or not reference(extensions["death_cause"]))):
        raise ValueError("invalid realm or death cause")
    if "cultivation" in extensions:
        whole(extensions["cultivation"])
    if "injuries" in extensions:
        injuries = extensions["injuries"]
        if not isinstance(injuries, list) or not all(map(reference, injuries)) or len(set(injuries)) != len(injuries):
            raise ValueError("injuries must have unique nonempty references")


def _index(rows, field, description):
    if not isinstance(rows, list) or any(not isinstance(row, dict) or not reference(row.get(field)) for row in rows):
        raise ValueError(f"invalid {description} records")
    return unique_records(rows, field)


def validate_runtime_state(domain, snapshot):
    """Validate all registered references and live scheduler/booking counterparts."""
    fields = {"schema_version", "world", "site_refs", "actors", "scheduled_events", "activity_work", "busy",
              "research_sites", "travel_routes"}
    if not isinstance(snapshot, dict) or not fields <= snapshot.keys() <= fields | {"transaction_state", "organization_state"} or snapshot["schema_version"] != SNAPSHOT_SCHEMA:
        raise ValueError("invalid P1 world snapshot structure")
    sites = snapshot["site_refs"]
    if not isinstance(sites, list) or not sites or not all(map(reference, sites)) or len(set(sites)) != len(sites):
        raise ValueError("invalid site registry")
    if "organization_state" in snapshot:
        organization = snapshot["organization_state"]
        if (not isinstance(organization, dict) or organization.keys() != {"schema_version","catalog","records","claims","labels"}
                or organization["schema_version"] != "npc-org-context/1"
                or not all(isinstance(organization[key], dict) for key in ("catalog","records","claims","labels"))):
            raise ValueError("invalid organization snapshot structure")
    world = snapshot["world"]
    required = {"at_s", "revision", "last_event_sequence", "actor_refs", "collective_owners", "resources",
                "transactions", "activities", "person_reservations"}
    if not isinstance(world, dict) or world.keys() != required:
        raise ValueError("invalid frozen world projection")
    at_s = whole(world["at_s"])
    if whole(world["revision"]) != at_s + whole(world["last_event_sequence"]):
        raise ValueError("world clock and revision disagree")
    actors, owners = registered_owners(domain["resource_ownership"], world)
    state = snapshot["actors"]
    if not isinstance(state, dict) or state.keys() != actors:
        raise ValueError("actor registry and state disagree")
    for ref, actor in state.items():
        validate_actor_state(actor, at_s, sites)
        if actor["actor_ref"] != ref:
            raise ValueError("actor state reference is mismatched")
    transactions = _index(world["transactions"], "transaction_ref", "transaction")
    transaction_state = snapshot.get("transaction_state")
    if bool(transactions) != (transaction_state is not None):
        raise ValueError("transaction world and its supporting records disagree")
    WorldLedger(world["resources"], owners, sites, domain["resources"])
    activities = _index(world["activities"], "activity_ref", "activity")
    bookings = _index(world["person_reservations"], "reservation_ref", "reservation")
    activity_fields = {"activity_ref", "kind", "transaction_ref", "time_reservation_refs", "phase",
                       "actual_start_s", "actual_end_s", "outcome_cause", "created_at_s"}
    booking_fields = {"reservation_ref", "actor_ref", "activity_ref", "transaction_ref", "reserved_at_s",
                      "start_s", "end_s", "status", "released_at_s"}
    for row in activities.values():
        linked = row.get("transaction_ref")
        cooperation = row.get("kind") == "cooperation"
        if (row.keys() != activity_fields
                or (cooperation and (linked not in transactions or transactions[linked]["kind"] != "cooperation"))
                or (not cooperation and (linked is not None or row["kind"] not in ("practice", "research", "travel")))
                or row["phase"] not in ("scheduled", "running", "completed", "failed", "canceled")
                or row["phase"] == "scheduled" and not cooperation
                or not isinstance(row["time_reservation_refs"], list)
                or len(row["time_reservation_refs"]) != (2 if cooperation else 1)
                or not all(map(reference, row["time_reservation_refs"]))):
            raise ValueError("invalid activity structure")
        for key in ("created_at_s", "actual_start_s", "actual_end_s"):
            value = row[key]
            if value is None and (key == "actual_end_s" or key == "actual_start_s" and cooperation):
                continue
            if whole(value) > at_s:
                raise ValueError("activity timestamp lies after the world clock")
        if not cooperation and row["actual_start_s"] != row["created_at_s"]:
            raise ValueError("ordinary activity start must match creation")
    for row in bookings.values():
        if (row.keys() != booking_fields
                or not reference(row["actor_ref"]) or row["actor_ref"] not in actors
                or not reference(row["activity_ref"]) or row["activity_ref"] not in activities):
            raise ValueError("invalid or orphan person booking")
        for key in ("reserved_at_s", "start_s", "end_s"):
            whole(row[key])
        if row["released_at_s"] is not None:
            whole(row["released_at_s"])
        activity = activities[row["activity_ref"]]
        if row["transaction_ref"] != activity["transaction_ref"]:
            raise ValueError("booking transaction disagrees with its activity")
        if row["transaction_ref"] is None and row["reserved_at_s"] != row["start_s"]:
            raise ValueError("ordinary activity booking must begin when recorded")
        if row["status"] == "running" and not state[row["actor_ref"]]["alive"]:
            raise ValueError("dead actor retains an active booking")
        if (activity["actual_start_s"] is not None
                and row["start_s"] >= state[row["actor_ref"]]["lifespan_end_s"]):
            raise ValueError("activity begins on or after actor death")
        if row["released_at_s"] is not None and row["released_at_s"] > state[row["actor_ref"]]["lifespan_end_s"]:
            raise ValueError("activity ends after actor death")
    validate_world_state(domain, world)
    if transaction_state is not None:
        _validate_transaction_state(transactions, transaction_state, at_s, world["resources"])
    busy = {row["actor_ref"]: row["activity_ref"] for row in bookings.values() if row["status"] == "running"}
    if snapshot["busy"] != busy:
        raise ValueError("active booking and busy actor index disagree")
    work = snapshot["activity_work"]
    if not isinstance(work, dict) or work.keys() != {ref for ref in busy.values() if activities[ref]["kind"] != "cooperation"}:
        raise ValueError("orphan or unavailable work payload")
    research = snapshot["research_sites"]
    if not isinstance(research, dict) or any(not reference(key) or value not in sites for key, value in research.items()):
        raise ValueError("invalid research site registry")
    routes = set()
    if not isinstance(snapshot["travel_routes"], list):
        raise ValueError("invalid travel route registry")
    for row in snapshot["travel_routes"]:
        if (not isinstance(row, dict) or row.keys() != {"origin", "destination", "seconds"}
                or row["origin"] not in sites or row["destination"] not in sites or row["origin"] == row["destination"]):
            raise ValueError("invalid travel route reference")
        key = row["origin"], row["destination"]
        if key in routes:
            raise ValueError("duplicate travel route")
        routes.add(key)
        whole(row["seconds"], minimum=1)
    if any(not actor["research_s"].keys() <= research.keys() for actor in state.values()):
        raise ValueError("actor progress names an unknown research subject")
    for ref, data in work.items():
        kind = activities[ref]["kind"]
        actor = state[bookings[activities[ref]["time_reservation_refs"][0]]["actor_ref"]]
        if not isinstance(data, dict) or not (
                kind == "practice" and not data
                or kind == "research" and data.keys() == {"subject_ref"} and research.get(data["subject_ref"]) == actor["site_ref"]
                or kind == "travel" and data.keys() == {"destination_ref"} and
                (actor["site_ref"], data["destination_ref"]) in routes):
            raise ValueError("active work has an invalid subject or route")

    jobs = _index(snapshot["scheduled_events"], "job_id", "scheduled event")
    orders, tracked = set(), set()
    for ref, job in jobs.items():
        if job.keys() != {"job_id", "kind", "at_s", "priority", "order", "params", "status", "result", "error"}:
            raise ValueError("invalid scheduled event structure")
        kind, params, status = job["kind"], job["params"], job["status"]
        validate_parameters(kind, params)
        order = whole(job["order"], minimum=1)
        valid_error = reference(job["error"]) if status == "failed" else job["error"] is None
        if (order in orders or whole(job["priority"]) != EVENT_TYPES[kind].priority or status not in LIVE | JOB_TERMINAL
                or not valid_error
                or status != "executed" and job["result"] is not None):
            raise ValueError("invalid scheduled event order, result or lifecycle")
        orders.add(order)
        tick = whole(job["at_s"])
        if status == "executed" and tick > at_s:
            raise ValueError("scheduled event executed before its due time")
        if kind == "activity_complete":
            activity = activities.get(params["activity_ref"])
            if activity is None or ref != f"complete:{params['activity_ref']}":
                raise ValueError("scheduled activity has an orphan or invalid reference")
            booking = bookings[activity["time_reservation_refs"][0]]
            phase, cause = activity["phase"], activity["outcome_cause"]
            matrix = {
                ("running", None): ("running", LIVE),
                ("completed", "completed"): ("completed", {"executed"}),
                ("canceled", "withdrawn"): ("released", {"canceled"}),
                ("failed", "no_fault"): ("released", {"invalidated"}),
            }
            rule = matrix.get((phase, cause))
            if (rule is None or booking["status"] != rule[0] or status not in rule[1]
                    or tick != booking["end_s"]):
                raise ValueError("activity, reservation and completion job terminal states disagree")
            if phase == "completed" and (activity["actual_end_s"] != tick or not reference(job["result"])):
                raise ValueError("completed activity must end at its deadline with an event reference")
            if phase == "failed" and (activity["actual_end_s"] != state[booking["actor_ref"]]["lifespan_end_s"]
                                      or activity["actual_end_s"] >= tick):
                raise ValueError("lifespan interruption must precede the scheduled activity completion")
            tracked.add(ref)
        elif kind == "lifespan_expired":
            actor = state.get(params["actor_ref"])
            if (actor is None or ref != f"lifespan:{params['actor_ref']}" or tick != actor["lifespan_end_s"]
                    or (actor["alive"] and status not in LIVE)
                    or (not actor["alive"] and (status != "executed" or not reference(job["result"])))):
                raise ValueError("life deadline job disagrees with actor state")
            tracked.add(ref)
        elif kind in {"transaction_deadline", "transaction_completion"}:
            transaction = transactions.get(params["transaction_ref"])
            if transaction is None or not ref.startswith(f"{params['transaction_ref']}:"):
                raise ValueError("transaction job has no matching transaction")
            if status in LIVE and (transaction["phase"] in TERMINAL or ref != job_ref(transaction, kind)
                    or tick != deadline(transaction) or (kind == "transaction_completion" and (
                        transaction["kind"] != "cooperation" or transaction["phase"] != "executing"))):
                raise ValueError("transaction job does not match its current deadline")
        elif kind == "remedy_deadline":
            case = (transaction_state or {}).get("disputes", {}).get(params["transaction_ref"])
            if case is None or ref != remedy_job_ref(params["transaction_ref"], params["proposal_version"]):
                raise ValueError("compensation deadline has no registered dispute")
            proposal = case["proposal"]
            if status in LIVE and (proposal is None or proposal["status"] != "held"
                    or proposal["proposal_version"] != params["proposal_version"] or proposal["expires_at_s"] != tick):
                raise ValueError("compensation deadline differs from the held proposal")
        elif ref != f"resource:{params['command_id']}" or status == "invalidated":
            raise ValueError("resource job and command reference disagree")
        elif status == "executed":
            result = job["result"]
            if (not isinstance(result, dict) or result.get("command_id") != params["command_id"]
                    or type(result.get("at_s")) is not int or result["at_s"] != tick
                    or result.get("decision") not in {"accepted", "rejected"}
                    or not isinstance(result.get("event_refs"), list)
                    or (result["decision"] == "accepted" and (
                        len(result["event_refs"]) != 1 or not reference(result["event_refs"][0])))
                    or result["decision"] == "rejected" and result["event_refs"]):
                raise ValueError("executed resource receipt must bind its task and actual due time")
        if status in LIVE and tick < at_s:
            raise ValueError("unprocessed scheduled event precedes world clock")
    expected = {f"complete:{ref}" for ref, row in activities.items() if row["kind"] != "cooperation"}
    expected.update(f"lifespan:{ref}" for ref, actor in state.items() if actor["lifespan_end_s"] > 0)
    if tracked != expected:
        raise ValueError("world is missing an activity or lifespan job")

    expected_transaction_jobs = set()
    for transaction in transactions.values():
        if transaction["phase"] not in TERMINAL:
            expected_transaction_jobs.add(job_ref(transaction, "transaction_deadline"))
            if transaction["phase"] == "executing" and transaction["kind"] == "cooperation":
                expected_transaction_jobs.add(job_ref(transaction, "transaction_completion"))
    for ref, case in (transaction_state or {}).get("disputes", {}).items():
        proposal = case["proposal"]
        if proposal is not None and proposal["status"] == "held":
            expected_transaction_jobs.add(remedy_job_ref(ref, proposal["proposal_version"]))
    if {ref for ref, job in jobs.items() if job["kind"] in {"transaction_deadline", "transaction_completion", "remedy_deadline"}
            and job["status"] in LIVE} != expected_transaction_jobs:
        raise ValueError("transaction is missing its current deadline jobs")


def _validate_transaction_state(transactions, state, now, resources):
    if not isinstance(state, dict) or not {"goals", "disputes", "outcomes", "contributions"} <= state.keys() <= {
            "goals", "disputes", "outcomes", "contributions", "dispute_commands"}:
        raise ValueError("invalid transaction support state")
    goals = state["goals"]
    if not isinstance(goals, dict) or any(not reference(ref) or whole(value, minimum=1) < 1
                                         for ref, value in goals.items()):
        raise ValueError("invalid registered cooperation goals")
    for field in ("disputes", "outcomes", "contributions"):
        if not isinstance(state[field], dict) or state[field].keys() - transactions.keys():
            raise ValueError("orphan transaction evidence")
    if state["outcomes"].keys() != {ref for ref, row in transactions.items() if row["phase"] in TERMINAL}:
        raise ValueError("transaction outcomes must cover the terminal records")
    for ref, tx in transactions.items():
        roles = set(tx["roles"].values())
        if tx["kind"] == "cooperation" and tx["terms"]["goal_ref"] not in goals:
            raise ValueError("cooperation transaction must reference a registered goal")
        outcomes = state["outcomes"].get(ref, {})
        if outcomes and (outcomes.keys() != roles or any(
                row.get("transaction_ref") != ref or row.get("peer_ref") not in roles - {actor}
                or row.get("cause") != tx["outcome_cause"] or row.get("observed_at_s") != tx["terminal_at_s"]
                or not reference(row.get("source_event_ref")) for actor, row in outcomes.items())):
            raise ValueError("relationship evidence does not bind terminal transaction parties")
        if ref in state["disputes"]:
            case = state["disputes"][ref]
            if tx["phase"] not in TERMINAL or case.get("opened_by") not in roles:
                raise ValueError("dispute must bind a terminal transaction party")
            _validate_proposal(case, roles, now, resources)
        for actor, row in state["contributions"].get(ref, {}).items():
            if (actor not in roles or tx["kind"] != "cooperation" or tx["started_at_s"] is None
                    or row.get("actor_ref") != actor or row.get("goal_ref") != tx["terms"]["goal_ref"]
                    or not tx["started_at_s"] <= whole(row.get("at_s")) <= now
                    or row.get("worked_s") != row["at_s"] - tx["started_at_s"]
                    or row["worked_s"] < goals[row["goal_ref"]] or not reference(row.get("event_ref"))):
                raise ValueError("invalid cooperation contribution")

    stocks = {row["resource_ref"]: row for row in resources}
    for ref, (amount, _) in protection(transactions, stocks, disputes=state["disputes"]).items():
        if amount and stocks[ref]["quantity"] < amount:
            raise ValueError("combined transaction and compensation holds exceed wallet stock")


def _validate_proposal(case, roles, now, resources):
    if case["status"] not in {"open", "resolved", "unresolved"}:
        raise ValueError("invalid dispute status")
    proposal = case["proposal"]
    if proposal is None:
        return
    fields = {"payer", "stones", "wallet_ref", "recipient_wallet_ref", "proposal_version", "status",
              "proposed_at_s", "expires_at_s"}
    if not isinstance(proposal, dict) or proposal.keys() != fields:
        raise ValueError("compensation proposal lacks reservation and deadline evidence")
    whole(proposal["stones"], minimum=1)
    start = whole(proposal["proposed_at_s"])
    expiry = whole(proposal["expires_at_s"])
    whole(proposal["proposal_version"], minimum=1)
    payer = proposal["payer"]
    status = proposal["status"]
    if (payer not in roles or status not in {"held", "paid", "rejected", "withdrawn", "expired"}
            or start > now or expiry - start != REMEDY_VALID_FOR_S
            or status == "held" and (case["status"] != "open" or now >= expiry)
            or status == "paid" and (case["status"] != "resolved" or not reference(case.get("payment_event_ref")))
            or status == "rejected" and case["status"] != "unresolved"
            or status == "expired" and now < expiry
            or status != "paid" and "payment_event_ref" in case):
        raise ValueError("compensation proposal lifecycle is inconsistent")
    payer_wallet, recipient_wallet = proposal["wallet_ref"], proposal["recipient_wallet_ref"]
    if not reference(payer_wallet) or not reference(recipient_wallet) or payer_wallet == recipient_wallet:
        raise ValueError("compensation proposal requires distinct wallets")
    if status == "held":
        wallets = {row["resource_ref"]: row["owner_ref"] for row in resources if row["kind"] == "spirit_stones"}
        if wallets.get(payer_wallet) != payer or wallets.get(recipient_wallet) not in roles - {payer}:
            raise ValueError("compensation hold does not bind both authoritative wallets")
