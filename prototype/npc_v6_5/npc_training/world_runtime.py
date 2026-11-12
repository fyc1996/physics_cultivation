"""P1-01 deterministic, headless authority for a small NPC world."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
from random import Random
from threading import RLock

from .autonomy import INVESTIGATION_EFFORT_S, RETRY_DELAY_S, generate_candidates, investigation_targets, research_location_beliefs, retry_key
from .actor_mind import ActorMinds, delivery_number, personal_resource_aliases
from .organization import OrganizationBook, VERSION as ORGANIZATION_VERSION
from .domain import load_domain, validate_action_terms
from .utility import score_candidates
from .versioning import digest_json
from .transaction_actions import COOPERATION_SCOPE, is_transaction_action
from .transactions import DISPUTE_COMMANDS, TransactionBook, validate_transaction_journal
from .world_ledger import WorldLedger, reference, whole
from .world_events import EVENT_SCHEMA, validate_authority_event
from .world_schedule import EVENT_TYPES, LIVE, TICK_ORDER_VERSION, EventQueue
from .world_state import ACTOR_SCHEMA, SNAPSHOT_SCHEMA, validate_actor_state, validate_runtime_state
from .world_semantics import (check_transaction_actor, personal_observations, registered_owners, unique_records,
                              furnace_use_effective, validate_person_time)


class ScheduledExecutionError(RuntimeError):
    def __init__(self, job_id, reason):
        self.job_id = job_id
        self.reason = reason
        super().__init__(f"{job_id}: {reason}")


class CommandRejected(ValueError):
    """A valid submission envelope whose command cannot execute."""


class WorldRuntime:
    def __init__(self, *, actors, sites, resources, collective_owners=(), travel_routes=None,
                 research_sites=None, public_research_topics=(), cooperation_goals=None, actor_minds=None,
                 mind_notices=(), organization_catalog=None, seed=0,
                 local_rules=None, party_consents=None, oversight=None,
                 allocation_authority=None, allocation_priority=None, allocation_requests=None,
                 extra_entities=()):
        self._domain, self._schema = load_domain()
        self._lock = RLock()
        self._rng = Random(whole(seed))
        self._at_s = 0
        self._sites = tuple(sites)
        if (not self._sites or not all(map(reference, self._sites)) or len(set(self._sites)) != len(self._sites)):
            raise ValueError("sites require unique nonempty references")
        rows = deepcopy(list(actors))
        if any(not isinstance(row, dict) or not reference(row.get("actor_ref")) for row in rows):
            raise ValueError("invalid actor reference")
        self._actors = unique_records(rows, "actor_ref")
        self._collectives = deepcopy(list(collective_owners))
        actor_registry, owner_registry = registered_owners(self._domain["resource_ownership"], {
            "actor_refs": list(self._actors), "collective_owners": self._collectives,
        })
        self._registered_actors = frozenset(actor_registry)
        self._registered_owners = frozenset(owner_registry)
        self._ledger = WorldLedger(resources, owner_registry, self._sites, self._domain["resources"])
        self._travel_routes = dict(travel_routes or {})
        for (origin, destination), seconds in self._travel_routes.items():
            if origin == destination or origin not in self._sites or destination not in self._sites:
                raise ValueError("travel route requires two distinct registered sites")
            whole(seconds, minimum=1)
        self._research_sites = dict(research_sites or {})
        if any(not reference(subject) or site not in self._sites for subject, site in self._research_sites.items()):
            raise ValueError("research subject requires a registered site")
        topics = tuple(public_research_topics)
        if (not all(map(reference, topics)) or len(set(topics)) != len(topics)
                or not set(topics) <= self._research_sites.keys()):
            raise ValueError("public research topics must be unique registered subjects")
        self._public_research_locations = {ref: self._research_sites[ref] for ref in topics}
        self._studied_research_locations = {ref: {} for ref in self._actors}
        self._journal = []
        self._organization = (None if organization_catalog is None else OrganizationBook(
            self._registered_actors, self._registered_owners - self._registered_actors,
            self._sites, self._research_sites, organization_catalog))
        self._organization_commands = {}
        self._transactions = TransactionBook(cooperation_goals or {})
        self._queue = EventQueue()
        self._resource_commands = {}
        self._closed_through_s = -1
        self._drained_through_s = -1
        self._activities = {}
        self._reservations = {}
        self._work = {}
        self._busy = {}
        self._results = {ref: [] for ref in self._actors}
        self._receipts = {}
        self._planned_receipts = {}
        self._autonomous_runs = {}
        self._utility_runs = {}
        self._utility_history = {}
        self._utility_logs = {}
        self._planning_rejections = {}
        self._local_rules = deepcopy(dict(local_rules or {}))
        self._party_consents = deepcopy(dict(party_consents or {}))
        self._oversight = deepcopy(dict(oversight or {}))
        self._allocation_authority = sorted(set(allocation_authority or ()))
        self._allocation_priority = list(allocation_priority or ())
        self._allocation_requests = deepcopy(dict(allocation_requests or {}))
        self._extra_entities = frozenset(extra_entities or ())
        self._allocations = {}
        self._reviews = {}
        self._authority_remedies = {}
        self._inquiries = {ref: [] for ref in self._actors}
        for ref, actor in sorted(self._actors.items()):
            required = {"actor_ref", "site_ref", "age_s", "remaining_lifespan_s"}
            if not required <= actor.keys() <= required | {"extensions", "alive", "lifespan_end_s"}:
                raise ValueError("invalid actor initialization fields")
            end = whole(actor.pop("remaining_lifespan_s"))
            alive = actor.pop("alive", end > 0)
            expected_end = actor.pop("lifespan_end_s", end)
            if whole(expected_end) != end or type(alive) is not bool or alive != (end > 0):
                raise ValueError("actor initial lifespan and alive state disagree")
            actor.update(schema_version=ACTOR_SCHEMA, initial_age_s=whole(actor.pop("age_s")),
                         lifespan_end_s=end, practice_s=0, research_s={}, extensions=actor.get("extensions", {}))
            validate_actor_state(self._actor_state(ref), self._at_s, self._sites)
            if end:
                self._queue.schedule(f"lifespan:{ref}", "lifespan_expired", end, {"actor_ref": ref})
        self._initial_mind_sites = {ref: actor["site_ref"] for ref, actor in self._actors.items()}
        self._initial_mind_resources = {ref: {} for ref in self._actors}
        stocks, _ = self._ledger.checkpoint()
        # The ledger preserves the host's input order when registering initial stock.
        for ref, stock in stocks.items():
            owner = stock["owner_ref"]
            if owner in self._initial_mind_resources:
                self._initial_mind_resources[owner][ref] = None
        mind_sources = self._registered_owners | set(self._sites) | self._research_sites.keys()
        self._minds = ActorMinds(
            self._registered_actors, {} if actor_minds is None else actor_minds,
            mind_sources, mind_sources | self._transactions.goals.keys() | self._extra_entities, notices=mind_notices,
            initial_objects={actor: self._mind_local_objects(actor) for actor in self._actors},
            initial_resources=self._initial_mind_resources, registered_resources=stocks,
        )
        self.validate_integrity()

    def save_game(self, path):
        """Atomically save this world to a trusted host path."""
        from .savegame import save_game

        save_game(self, path)

    @classmethod
    def load_game(cls, path):
        """Read and validate a complete checkpoint before returning a new world."""
        from .savegame import load_game

        return load_game(cls, path)

    def draw_random(self):
        """Consume the world's deterministic random stream for trusted host logic."""
        with self._lock:
            return self._rng.random()

    @property
    def _revision(self):
        return self._at_s + len(self._journal)

    def _actor_state(self, ref):
        actor = self._actors[ref]
        end = actor["lifespan_end_s"]
        return dict(deepcopy(actor), age_s=actor["initial_age_s"] + min(self._at_s, end),
                    remaining_lifespan_s=max(0, end - self._at_s), alive=self._at_s < end)

    def _snapshot(self):
        world = dict(at_s=self._at_s, revision=self._revision, last_event_sequence=len(self._journal),
                     actor_refs=sorted(self._actors), collective_owners=deepcopy(self._collectives),
                     resources=self._ledger.resources(), transactions=deepcopy(list(self._transactions.records.values())),
                     activities=deepcopy(list(self._activities.values())),
                     person_reservations=deepcopy(list(self._reservations.values())))
        transaction_state = {}
        if self._transactions.records:
            transaction_state["transaction_state"] = {
                name: deepcopy(getattr(self._transactions, name)) for name in ("goals", "disputes", "outcomes", "contributions")}
            bindings = {receipt["event_refs"][-1]: {"command": command, "receipt": receipt}
                        for _, receipt, command in self._receipts.values()
                        if receipt["decision"] == "accepted" and command["action"]["template"] in DISPUTE_COMMANDS}
            if bindings:
                transaction_state["transaction_state"]["dispute_commands"] = deepcopy(bindings)
        organization = {} if self._organization is None else {"organization_state": self._organization.snapshot()}
        return dict(schema_version=SNAPSHOT_SCHEMA, world=world, site_refs=list(self._sites),
                    **transaction_state, **organization,
                    actors={ref: self._actor_state(ref) for ref in sorted(self._actors)},
                    scheduled_events=self._queue.records(), activity_work=deepcopy(self._work), busy=dict(self._busy),
                    research_sites=dict(self._research_sites),
                    travel_routes=[dict(origin=origin, destination=destination, seconds=seconds)
                                   for (origin, destination), seconds in sorted(self._travel_routes.items())])

    def validate_integrity(self, snapshot=None, *, events=None):
        with self._lock:
            if snapshot is not None:
                validate_runtime_state(self._domain, snapshot)
                if events is not None:
                    self._validate_journal(snapshot, events)
                return
            if events is not None:
                raise ValueError("external history requires its matching snapshot")
            self._queue.validate_heap()
            state = self._snapshot()
            validate_runtime_state(self._domain, state)
            journal = self._validate_journal(state, self._journal)
            jobs = {row["params"]["command_id"]: row for row in state["scheduled_events"]
                    if row["kind"] == "resource_change"}
            for command_id, record in self._resource_commands.items():
                job = jobs.pop(command_id, None)
                status, receipt = record["status"], record["receipt"]
                if record["planned_at_s"] is not None:
                    expected_status = {"reserved": "pending", "failed": "failed", "canceled": "canceled",
                                       "succeeded": "executed", "rejected": "executed"}.get(status)
                    if (job is None or job["status"] != expected_status or job["at_s"] != record["planned_at_s"]
                            or job["params"]["operations"] != record["operations"] or job["result"] != receipt
                            or job["error"] != record["error"]):
                        raise ValueError("scheduled resource job conflicts with its command registration")
                elif job is not None or status not in ("succeeded", "rejected", "failed"):
                    raise ValueError("immediate resource command has an invalid status or scheduled job")
                if record["digest"] != digest_json(record["operations"]):
                    raise ValueError("resource command operations differ from their registration digest")
                if (status in {"succeeded", "rejected"}) != (receipt is not None):
                    raise ValueError("resource command result is missing or out of phase")
                if receipt is not None:
                    source = ({"kind": "scheduled", "ref": f"resource:{command_id}"} if job is not None
                              else {"kind": "authority_command", "ref": command_id})
                    self._validate_stock_receipt(receipt, command_id, job["at_s"] if job is not None else receipt["at_s"],
                                                 source, journal)
                    decision = "accepted" if status == "succeeded" else "rejected"
                    if (receipt["decision"] != decision or decision == "accepted"
                            and journal[receipt["event_refs"][0]]["data"]["operations"] != record["operations"]):
                        raise ValueError("stock receipt conflicts with its registered operations or status")
            if jobs:
                raise ValueError("scheduled resource job has no command registration")

    @staticmethod
    def _validate_stock_receipt(receipt, command_id, tick, source, journal):
        if (not isinstance(receipt, dict) or receipt.get("command_id") != command_id
                or receipt.get("at_s") != tick or not isinstance(receipt.get("event_refs"), list)):
            raise ValueError("resource receipt does not bind the actual command and execution time")
        refs = receipt["event_refs"]
        if receipt.get("decision") == "accepted":
            event = journal.get(refs[0]) if len(refs) == 1 and reference(refs[0]) else None
            if (event is None or event["kind"] != "resource_changed" or event["at_s"] != tick
                    or event["source"] != source):
                raise ValueError("stock receipt conflicts with its journal event")
        elif receipt.get("decision") != "rejected" or refs:
            raise ValueError("rejected stock receipt must not reference success events")

    def _validate_journal(self, snapshot, events):
        world = snapshot["world"]
        if not isinstance(events, list) or len(events) != world["last_event_sequence"]:
            raise ValueError("full history must cover every world event")
        actors, owners = registered_owners(self._domain["resource_ownership"], world)
        journal, endings = {}, {}
        org_state = snapshot.get("organization_state")
        organization = (None if org_state is None else OrganizationBook(
            actors, owners - actors, snapshot["site_refs"], snapshot["research_sites"], org_state["catalog"]))
        organization_commands = set()
        investigated = set()
        research_starts, completed_research = {}, {}
        scheduled = {job["job_id"]: job for job in snapshot["scheduled_events"]}
        previous = (0, -1, 0, 0)
        for seq, event in enumerate(events, 1):
            if not isinstance(event, dict) or not previous[0] <= whole(event.get("at_s")) <= world["at_s"]:
                raise ValueError("journal is not in stable time order")
            identity = dict(event_ref=f"event.{seq}", sequence=seq, at_s=event["at_s"])
            validate_authority_event(self._domain, event, identity=identity, actors=actors, owners=owners,
                                     sites=snapshot["site_refs"])
            source = event["source"]
            if source["kind"] == "scheduled":
                job = scheduled.get(source["ref"])
                if job is None or job["at_s"] != event["at_s"] or job["status"] != "executed":
                    raise ValueError("journal event does not bind an executed job at its actual time")
                order = (event["at_s"], job["priority"], job["order"], (-1 if event["kind"] == "transaction_transition" else int(event["kind"] == "lifespan_expired")))
            else:
                order = (event["at_s"], len(EVENT_TYPES), seq, 0)
            if order < previous:
                raise ValueError("journal event violates the frozen same-second phase order")
            previous = order
            if event["kind"] == "organization_changed":
                detail = event["data"]
                command_id = detail["command_id"]
                if organization is None or command_id in organization_commands:
                    raise ValueError("organization event has no registry or duplicates a command")
                affected = organization.apply(detail["operation"], detail["payload"], event["at_s"],
                                              event["event_ref"], journal.keys())
                if affected != detail["affected_actors"]:
                    raise ValueError("organization event actor index differs from replay")
                organization_commands.add(command_id)
            elif event["kind"] == "investigation_result":
                detail = event["data"]
                scope = detail["actor_ref"], detail["subject_ref"], detail["site_ref"]
                if scope in investigated or detail["subject_ref"] not in snapshot["research_sites"]:
                    raise ValueError("invalid or repeated investigation subject")
                expected = self._inspection_outcome(organization, snapshot["research_sites"], *scope, event["at_s"])
                if detail["outcome"] != expected:
                    raise ValueError("investigation result disagrees with the authority at observation time")
                investigated.add(scope)
            elif event["kind"] == "activity_started" and event["data"]["action_template"] == "knowledge.research":
                basis = event.get("organization_basis")
                if organization is None:
                    if basis is not None:
                        raise ValueError("organization evidence requires a registry")
                else:
                    if basis is None or snapshot["research_sites"].get(basis["subject_ref"]) != basis["site_ref"]:
                        raise ValueError("research must bind its organization scope")
                    work = snapshot["activity_work"].get(event["data"]["activity_ref"])
                    if work is not None and work.get("subject_ref") != basis["subject_ref"]:
                        raise ValueError("research scope differs from booked work")
                    expected = organization.authorize_research(event["data"]["actor_ref"], basis["site_ref"],
                                                               basis["subject_ref"], event["at_s"])
                    if expected != basis:
                        raise ValueError("invalid historical organization permission or rule")
                    research_starts[event["data"]["activity_ref"]] = (event["data"]["actor_ref"], basis["subject_ref"])
            journal[event["event_ref"]] = event
            if event["kind"] == "activity_ended":
                activity, bookings_ = event["data"]["activity_state"], [event["data"]["person_reservation"]]
                if organization is not None and activity["kind"] == "research":
                    binding = research_starts.get(activity["activity_ref"])
                    if binding is None or binding[0] != bookings_[0]["actor_ref"]:
                        raise ValueError("research result is missing its authorized start")
                    if activity["phase"] == "completed":
                        progress = completed_research.setdefault(binding[0], {})
                        progress[binding[1]] = progress.get(binding[1], 0) + event["at_s"] - bookings_[0]["start_s"]
            elif event["kind"] == "transaction_transition" and event["data"]["transaction"]["phase"] in {
                    "settled", "failed", "canceled"}:
                activity, bookings_ = event["data"]["activity"], event["data"]["bookings"]
            else:
                activity = None
            if activity is not None:
                ref = activity["activity_ref"]
                if ref in endings:
                    raise ValueError("activity has more than one terminal event")
                endings[ref] = (activity, {row["reservation_ref"]: row for row in bookings_}, event["at_s"])
        terminal = {row["activity_ref"]: row for row in world["activities"]
                    if row["phase"] in {"completed", "failed", "canceled"}}
        bookings = {row["reservation_ref"]: row for row in world["person_reservations"]}
        if endings.keys() != terminal.keys() or any(
                details != (terminal[ref], {key: bookings[key] for key in terminal[ref]["time_reservation_refs"]},
                            terminal[ref]["actual_end_s"]) for ref, details in endings.items()):
            raise ValueError("terminal activity and authoritative ending disagree")
        for job in snapshot["scheduled_events"]:
            if job["status"] != "executed":
                continue
            source = {"kind": "scheduled", "ref": job["job_id"]}
            if job["kind"] == "resource_change":
                receipt = job["result"]
                self._validate_stock_receipt(receipt, job["params"]["command_id"], job["at_s"], source, journal)
                if (receipt["decision"] == "accepted"
                        and journal[receipt["event_refs"][0]]["data"]["operations"] != job["params"]["operations"]):
                    raise ValueError("scheduled stock event differs from its registered operations")
                continue
            event = journal.get(job["result"])
            if job["kind"] in {"transaction_deadline", "transaction_completion"}:
                if job["kind"] == "transaction_completion" and job["result"] is None:
                    continue
                expected_kind = "complete_due" if job["kind"] == "transaction_completion" else "expire"
                if (event is None or event["kind"] != "transaction_transition" or event["source"] != source
                        or event["at_s"] != job["at_s"]
                        or event["data"]["transaction"]["transaction_ref"] != job["params"]["transaction_ref"]
                        or event["data"]["event"]["transaction_event"]["event"] != expected_kind):
                    raise ValueError("executed transaction job is missing its authoritative result event")
                continue
            if job["kind"] == "remedy_deadline":
                if (event is None or event["kind"] != "transaction_note" or event["source"] != source
                        or event["at_s"] != job["at_s"] or event["data"]["operation"] != "remedy_expired"
                        or event["data"]["transaction_ref"] != job["params"]["transaction_ref"]
                        or event["data"]["details"]["proposal"]["proposal_version"] != job["params"]["proposal_version"]):
                    raise ValueError("executed compensation deadline lacks its release event")
                continue
            expected = (event if event is not None and event["kind"] == "activity_ended"
                        and event["data"]["activity_ref"] == job["params"]["activity_ref"] else None
                        ) if job["kind"] == "activity_complete" else (
                            event if event is not None and event["kind"] == "lifespan_expired"
                            and event["data"]["actor_ref"] == job["params"]["actor_ref"] else None)
            if event is None or event != expected or event["at_s"] != job["at_s"] or event["source"] != source:
                raise ValueError("executed job is missing its authoritative result event")
        if organization is not None:
            if organization.snapshot() != org_state:
                raise ValueError("organization snapshot differs from authoritative history")
            if any(row["research_s"] != completed_research.get(actor, {}) for actor, row in snapshot["actors"].items()):
                raise ValueError("research progress differs from authorized research history")
        validate_transaction_journal(self._domain, snapshot, journal)
        return journal

    def snapshot(self):
        """Return a detached and validated authority snapshot."""
        with self._lock:
            self.validate_integrity()
            return self._snapshot()

    def observe(self, actor_ref):
        with self._lock:
            if not reference(actor_ref) or actor_ref not in self._registered_actors:
                raise ValueError("unregistered observation recipient")
            view = dict(at_s=self._at_s, actor=self._actor_state(actor_ref),
                        resources=self._ledger.resources(actor_ref),
                        activity_results=deepcopy([row for row in self._results[actor_ref] if row["kind"] == "activity_result"]))
            records, disputes, outcomes, contributions = self._transactions.view(actor_ref)
            if records:
                protected = self._transactions.protected(self)
                view.update(transactions=records, disputes=disputes, relationship_evidence=outcomes,
                            transaction_observations=deepcopy([row for row in self._results[actor_ref]
                                                              if row["kind"] != "activity_result"]),
                            cooperation_contributions=contributions,
                            available_resources={row["resource_ref"]: row["quantity"] - protected.get(
                                row["resource_ref"], (0, None))[0] for row in view["resources"]})
                if any(record["kind"] == "cooperation" for record in records):
                    view["cooperation_scope"] = dict(COOPERATION_SCOPE)
            findings = self._personal_investigations(actor_ref)
            if findings:
                view["investigation_results"] = findings
            return {**view, "observation_ref": digest_json(view)}

    def _personal_investigations(self, actor_ref):
        findings = []
        for event in self._journal:
            if event["kind"] != "investigation_result" or event["data"]["recipient_ref"] != actor_ref:
                continue
            result = event["data"]
            findings.append(dict(ref=f"inspection.{len(findings) + 1}", subject_ref=result["subject_ref"],
                                 site_ref=result["site_ref"], outcome=result["outcome"], observed_at_s=event["at_s"]))
        return findings

    @staticmethod
    def _inspection_beliefs(actor_ref, findings):
        return [dict(ref=row["ref"], subject_ref=row["subject_ref"],
                     claim_key="research_topic" if row["outcome"] == "verified" else "research_inspection",
                     claim_value=row["site_ref"], stance="supported" if row["outcome"] == "verified" else "unresolved",
                     confidence=1, learned_at_s=row["observed_at_s"], provenance="firsthand",
                     source_ref=actor_ref, visible_to_self=True, observed_event_refs=[row["ref"]]) for row in findings]

    def _mind_local_objects(self, actor):
        sites = {self._initial_mind_sites[actor], self._actors[actor]["site_ref"]}
        return sites | {actor} | {ref for ref, location in self._public_research_locations.items() if location in sites}

    def _established_local_research(self, actor):
        site = self._actors[actor]["site_ref"]
        locations = self._public_research_locations | self._studied_research_locations[actor]
        return {ref for ref, location in locations.items() if location == site}

    def _local_research(self, actor, beliefs, established=None):
        site = self._actors[actor]["site_ref"]
        if established is None:
            established = self._established_local_research(actor)
        claims = research_location_beliefs(beliefs, self._at_s)
        local_reports = {ref for ref, rows in claims.items() if any(row["claim_value"] == site for row in rows)}
        return sorted(established | local_reports)

    def _planning_facilities(self, actor, records, aliases):
        owned = {row["resource_ref"]: row["quantity"] for row in self._ledger.resources(actor)
                 if row["kind"] == "furnace"}
        reservations = {aliases[ref]: [] for ref in owned}
        for record in records:
            for row in record["reservations"]:
                ref = row["resource_ref"]
                if ref in owned and row["kind"] == "furnace" and row["status"] == "held":
                    reservations[aliases[ref]].append((row["start_s"], row["until_s"]))
        free = {aliases[ref]: max(0, amount - bool(reservations[aliases[ref]])) for ref, amount in owned.items()}
        return free, reservations

    def _mind_resources(self, actor, records):
        # Learn from initial holdings and this actor's credits in committed posting order.
        acquisitions = dict(self._initial_mind_resources[actor])
        known_terms = set()
        for event in self._journal:
            if actor not in event["actor_refs"]:
                continue
            data = event["data"]
            transaction = None
            if event["kind"] == "resource_changed":
                postings = data["postings"]
            elif event["kind"] == "transaction_transition":
                postings = data["event"]["resource_deltas"]
                transaction = data["transaction"]["transaction_ref"]
                item = data["transaction"]["terms"].get("item_ref")
                if item is not None and delivery_number(item) is None:
                    known_terms.add(item)
            else:
                continue
            for posting in postings:
                if (posting["account_ref"] != actor or posting["bucket"] != "owned"
                        or posting["quantity_delta"] <= 0):
                    continue
                ref = posting["resource_ref"]
                origin = transaction if transaction is not None and ref == f"{transaction}.delivery" else None
                acquisitions.setdefault(ref, origin)
        transactions = {row["transaction_ref"]: f"commitment.{i}" for i, row in enumerate(records, 1)}
        aliases = personal_resource_aliases(acquisitions, transactions)
        for ref in known_terms:
            aliases.setdefault(ref, f"stock:{ref}")
        return aliases

    def observe_mind(self, actor_ref):
        """Build the actor's model input from their current state and delivered observations."""
        with self._lock:
            if not reference(actor_ref) or actor_ref not in self._registered_actors:
                raise ValueError("unregistered observation recipient")
            records, _, outcomes, _ = self._transactions.view(actor_ref)
            resources = self._ledger.resources(actor_ref)
            held = self._transactions.protected(self)
            disclosures = [row for row in self._results[actor_ref] if row["recipient_ref"] == actor_ref
                           and row["observed_at_s"] <= self._at_s]
            visible_activities = {row["payload"]["subject_ref"] for row in disclosures if row["kind"] == "activity_result"}
            mind = self._minds.project(
                actor_ref, self._at_s, state=self._actor_state(actor_ref), resources=resources,
                protected={row["resource_ref"]: held[row["resource_ref"]]
                           for row in resources if row["resource_ref"] in held},
                records=records, outcomes=outcomes, disclosures=disclosures,
                activity_kinds={ref: self._activities[ref]["kind"] for ref in visible_activities},
                bookings=[row for row in self._reservations.values() if row["actor_ref"] == actor_ref],
                resource_aliases=self._mind_resources(actor_ref, records),
            )
            findings = self._personal_investigations(actor_ref)
            mind["beliefs"].extend(self._inspection_beliefs(actor_ref, findings))
            mind["beliefs"].extend(deepcopy(row) for row in self._inquiries.get(actor_ref, ())
                                   if row["learned_at_s"] <= self._at_s)
            mind["experience_samples"].extend(dict(event_ref=row["ref"], occurred_at_s=row["observed_at_s"],
                observed_at_s=row["observed_at_s"], category="inspect",
                status="success" if row["outcome"] == "verified" else "failure", peer_ref=None,
                observed_progress_delta=None, observed_loss=None, source_reliability=1,
                observation_confidence=1, context_similarity=None) for row in findings)
            return mind

    def observe_organization_context(self, actor_ref):
        with self._lock:
            if not reference(actor_ref) or actor_ref not in self._registered_actors:
                raise ValueError("unregistered organization observer")
            if self._organization is None:
                return dict(schema_version=ORGANIZATION_VERSION, observed_at_s=self._at_s, claims=[])
            return self._organization.observe(actor_ref, self._at_s)

    def change_organization(self, command_id, operation, payload):
        """Trusted host entry point. Stage the registry and publish one authoritative event."""
        if not reference(command_id) or not reference(operation) or not isinstance(payload, dict):
            raise ValueError("organization command requires an id, operation and payload")
        try:
            signature = digest_json((operation, payload))
        except (TypeError, ValueError) as error:
            raise ValueError("organization command payload must be JSON") from error
        with self._lock:
            if self._organization is None:
                raise ValueError("organization context is not configured")
            previous = self._organization_commands.get(command_id)
            if previous is not None:
                if previous[0] != signature:
                    raise ValueError("organization command id conflict")
                return deepcopy(previous[1])
            self.advance(self._at_s)
            whole(self._revision + 1)
            next_state = deepcopy(self._organization)
            identity = self._event_identity()
            actors = next_state.apply(operation, payload, self._at_s, identity["event_ref"],
                                      {row["event_ref"] for row in self._journal})
            with self._atomic():
                ref = self._publish("organization_changed", dict(command_id=command_id, operation=operation,
                                    payload=payload, affected_actors=actors), source_kind="authority_command",
                                    source_ref=command_id, actors=actors)
                receipt = self._receipt(command_id, event_refs=[ref])
                self._organization = next_state
                self._organization_commands[command_id] = signature, deepcopy(receipt)
            return receipt

    def _planning_transactions(self, actor_ref, records, aliases, contributions):
        protocol = self._domain["transaction_protocol"]
        for i, row in enumerate(records, 1):
            ref = f"commitment.{i}"
            kind = row["kind"]
            terms = deepcopy(row["terms"])
            if "item_ref" in terms:
                terms["item_ref"] = aliases.get(terms["item_ref"], f"{ref}.item")
            permitted = []
            for template, phases in protocol["accepted_source_phases"].items():
                spec = self._domain["action_templates"][template]
                if (row["phase"] not in phases or spec["transaction_kind"] not in {"*", kind}
                        or template in {"transaction.deliberate_breach", "transaction.compensate"}):
                    continue
                try:
                    check_transaction_actor(protocol, row, spec["event"], template, actor_ref)
                except ValueError:
                    continue
                permitted.append(template)
            reported = contributions.get(row["transaction_ref"], {})
            progress_at = None
            if kind == "cooperation" and row["started_at_s"] is not None:
                progress_at = row["started_at_s"] + 1
            due = (row["offer_expires_at_s"] if row["phase"] in {"offered", "negotiating"}
                   else row["fulfillment_due_at_s"])
            yield dict(ref=ref, version=row["terms_version"], kind=kind, phase=row["phase"], terms=terms,
                       subject_ref=terms.get("item_ref", terms.get("goal_ref")),
                       peer_ref=next(p for p in row["roles"].values() if p != actor_ref),
                       own_role=next(role for role, person in row["roles"].items() if person == actor_ref),
                       offer_expires_at_s=row["offer_expires_at_s"], start_not_before_s=row["start_not_before_s"],
                       start_before_s=row["start_before_s"], scheduled_start_at_s=row["scheduled_start_at_s"],
                       due_at_s=due, terminal_at_s=row["terminal_at_s"], outcome_cause=row["outcome_cause"],
                       permitted=permitted, own_is_offer_author=row["offer_author_ref"] == actor_ref,
                       progress_at_s=progress_at, own_progress_recorded=actor_ref in reported,
                       both_progress_recorded=len(reported) == 2)

    def observe_planning(self, actor_ref):
        """Return the frozen mind and supplemental information visible to this actor."""
        with self._lock:
            mind = self.observe_mind(actor_ref)
            site = self._actors[actor_ref]["site_ref"]
            records, _, _, contributions = self._transactions.view(actor_ref)
            aliases = self._mind_resources(actor_ref, records)
            bookings = [dict(start_s=r["start_s"], end_s=r["end_s"], running=r["status"] == "running")
                        for r in self._reservations.values()
                        if r["actor_ref"] == actor_ref and r["status"] in {"held", "running"}]
            resources = mind["own_resources"]
            facilities, facility_reservations = self._planning_facilities(actor_ref, records, aliases)
            established = self._established_local_research(actor_ref)
            return dict(schema_version="npc-planning-observation/1", actor_ref=actor_ref, mind=mind, site_ref=site,
                        organization=self.observe_organization_context(actor_ref),
                        local_research=self._local_research(actor_ref, mind["beliefs"], established),
                        established_local_research=sorted(established),
                        available_facilities=facilities, facility_reservations=facility_reservations,
                        researched=sorted(self._actors[actor_ref]["research_s"]),
                        known_resource_refs=sorted(self._minds.resource_refs(actor_ref, self._at_s, aliases)),
                        bookings=sorted(bookings, key=lambda row: (row["start_s"], row["end_s"])),
                        transactions=list(self._planning_transactions(actor_ref, records, aliases, contributions)),
                        available_stones=resources["spirit_stones"] - resources["reserved_spirit_stones"],
                        available_materials={row["item_ref"]: row["available_quantity"] for row in resources["materials"]},
                        recent_rejections=sorted(key for key, until in self._planning_rejections.get(actor_ref, {}).items()
                                                 if self._at_s < until))

    def plan_actions(self, actor_ref):
        context = self.observe_planning(actor_ref)
        return dict(actor_ref=actor_ref, observation_ref=digest_json(context),
                    observed_at_s=context["mind"]["observed_at_s"], candidates=generate_candidates(context))

    def _planned_terms(self, actor_ref, candidate):
        template, terms = candidate["template"], deepcopy(candidate["terms"])
        original = None
        personal = terms.get("transaction_ref")
        if personal is not None:
            records, _, _, _ = self._transactions.view(actor_ref)
            original = {f"commitment.{i}": item for i, item in enumerate(records, 1)}[personal]
            terms["transaction_ref"] = original["transaction_ref"]
        target = terms.get("revised_terms", terms)
        if "item_ref" in target:
            if original is not None and template in {"commission.deliver", "transaction.counter"}:
                target["item_ref"] = original["terms"]["item_ref"]
            else:
                target["item_ref"] = self.resolve_mind_resource_ref(actor_ref, target["item_ref"])
        return terms

    def submit_candidate(self, actor_ref, observation_ref, candidate_id, command_id):
        """Execute an unchanged visible choice through the P1 authority."""
        if not all(map(reference, (actor_ref, observation_ref, candidate_id, command_id))):
            raise ValueError("invalid planned command identity")
        with self._lock:
            key = actor_ref, command_id
            binding = observation_ref, candidate_id
            previous = self._planned_receipts.get(key)
            if previous is not None:
                if previous[0] != binding:
                    raise ValueError("planned command id conflict")
                return deepcopy(previous[1])
            if key in self._receipts or key in self._utility_runs:
                raise ValueError("planned command id already used by another command")
            batch = self.plan_actions(actor_ref)
            if observation_ref != batch["observation_ref"]:
                raise ValueError("stale planning observation")
            choice = next((row for row in batch["candidates"] if row["candidate_id"] == candidate_id), None)
            if choice is None or not choice["can_propose"] or not choice["can_execute"]:
                raise ValueError("candidate is unavailable for execution")
            terms = self._planned_terms(actor_ref, choice)
            if choice["template"] == "cooperation.progress":
                try:
                    report = self.record_cooperation_progress(actor_ref, terms["transaction_ref"], terms["expected_version"])
                except ValueError as error:
                    receipt = self._receipt(command_id, str(error))
                else:
                    receipt = self._receipt(command_id, event_refs=[report["event_ref"]])
            else:
                observation = self.observe(actor_ref)
                receipt = self.submit(actor_ref, dict(command_id=command_id, expected_world_revision=None,
                    action=dict(action_id=command_id, actor_ref=actor_ref, observation_ref=observation["observation_ref"],
                                observed_at_s=observation["at_s"], template=choice["template"], terms=terms)))
            if receipt["decision"] == "rejected":
                rejections = self._planning_rejections.setdefault(actor_ref, {})
                self._planning_rejections[actor_ref] = {k: t for k, t in rejections.items() if t > self._at_s}
                delay = 1 if choice["template"] == "cooperation.progress" else RETRY_DELAY_S
                self._planning_rejections[actor_ref][retry_key(choice, self._actors[actor_ref]["site_ref"])] = self._at_s + delay
            self._planned_receipts[key] = binding, deepcopy(receipt)
            return receipt

    def autonomous_step(self, actor_ref, command_id):
        """Choose one bounded plan action without Utility AI and submit it to the authority."""
        if not reference(actor_ref) or not reference(command_id):
            raise ValueError("invalid autonomous command identity")
        with self._lock:
            key = actor_ref, command_id
            if key in self._autonomous_runs:
                return deepcopy(self._autonomous_runs[key])
            if key in self._planned_receipts or key in self._receipts or key in self._utility_runs:
                raise ValueError("autonomous command id already used")
            batch = self.plan_actions(actor_ref)
            choice = max((row for row in batch["candidates"] if row["can_execute"]),
                         key=lambda row: row["priority"], default=None)
            receipt = None if choice is None else self.submit_candidate(
                actor_ref, batch["observation_ref"], choice["candidate_id"], command_id)
            result = dict(candidate=choice, receipt=receipt)
            self._autonomous_runs[key] = deepcopy(result)
            return result

    def _utility_plan(self, actor_ref, mode):
        context = self.observe_planning(actor_ref)
        observation_ref = digest_json(context)
        candidates = generate_candidates(context)
        history = self._utility_history.get(actor_ref, ())
        scores = score_candidates(context, candidates, mode=mode, history=history)
        scoring_ref = digest_json((observation_ref, mode, scores["config_sha256"], history))
        return candidates, dict(scores, actor_ref=actor_ref, observation_ref=observation_ref,
                                observed_at_s=context["mind"]["observed_at_s"], scoring_ref=scoring_ref)

    def score_actions(self, actor_ref, *, mode="runtime"):
        """Score one personal candidate batch without advancing the world."""
        with self._lock:
            _, scores = self._utility_plan(actor_ref, mode)
            return scores

    def score_candidates_for(self, actor_ref, candidates, *, mode="runtime"):
        """Score an explicit candidate batch using only this actor's visible planning context."""
        with self._lock:
            context = self.observe_planning(actor_ref)
            observation_ref = digest_json(context)
            history = self._utility_history.get(actor_ref, ())
            scores = score_candidates(context, candidates, mode=mode, history=history)
            scoring_ref = digest_json((observation_ref, mode, scores["config_sha256"], history))
            return dict(scores, actor_ref=actor_ref, observation_ref=observation_ref,
                        observed_at_s=context["mind"]["observed_at_s"], scoring_ref=scoring_ref)

    def utility_step(self, actor_ref, command_id, *, mode="runtime"):
        """Choose a P1-05 action and submit the original bound P1-04 candidate."""
        if not reference(actor_ref) or not reference(command_id):
            raise ValueError("invalid utility decision identity")
        with self._lock:
            key = actor_ref, command_id
            previous = self._utility_runs.get(key)
            if previous is not None:
                if previous[0] != mode:
                    raise ValueError("utility decision id already used with another scoring mode")
                return deepcopy(previous[1])
            if key in self._autonomous_runs or key in self._planned_receipts or key in self._receipts:
                raise ValueError("utility decision id already used")
            candidates, evaluated = self._utility_plan(actor_ref, mode)
            selected = evaluated["selected_candidate_id"]
            choice = next((row for row in candidates if row["candidate_id"] == selected), None)
            audit = dict(evaluated, decision_id=command_id)
            self._utility_logs[key] = dict(deepcopy(audit), execution=None)
            receipt = None
            if choice is not None:
                try:
                    receipt = self.submit_candidate(actor_ref, evaluated["observation_ref"], selected, command_id)
                except (RuntimeError, ValueError) as error:
                    self._utility_logs[key]["execution"] = dict(command_id=command_id, at_s=self._at_s,
                                                               decision="error", reason=type(error).__name__)
                    raise
                scored_row = next(row for row in evaluated["scores"] if row["candidate_id"] == selected)
                history = self._utility_history.setdefault(actor_ref, [])
                history.append(dict(decision_id=command_id, at_s=evaluated["observed_at_s"],
                                    template=choice["template"], attempt=scored_row["attempt"],
                                    route=scored_row["route"], decision=receipt["decision"]))
                if len(history) > 64:
                    del history[:-64]
            self._utility_logs[key]["execution"] = (
                {field: receipt[field] for field in ("command_id","at_s","decision","reason")} if receipt is not None else None
            )
            result = dict(candidate=choice, receipt=receipt, decision_id=command_id)
            self._utility_runs[key] = mode, deepcopy(result)
            return result

    def utility_log(self, actor_ref, decision_id):
        """Return a detached actor-local audit of a utility decision and its execution."""
        if not reference(actor_ref) or not reference(decision_id):
            raise ValueError("invalid utility decision identity")
        with self._lock:
            audit = self._utility_logs.get((actor_ref, decision_id))
            if audit is None:
                raise ValueError("utility decision is unavailable to this actor")
            return deepcopy(audit)

    def set_mind_goals(self, actor_ref, goals):
        """Replace goals using only objects known to the actor named by the trusted caller."""
        with self._lock:
            if not reference(actor_ref) or actor_ref not in self._registered_actors:
                raise ValueError("unregistered mind actor")
            records, _, _, _ = self._transactions.view(actor_ref)
            objects = self._mind_local_objects(actor_ref)
            objects.update(self._local_research(actor_ref, self._minds.visible_beliefs(actor_ref, self._at_s)))
            for row in records:
                objects.update(row["roles"].values())
                if row["kind"] == "cooperation":
                    objects.add(row["terms"]["goal_ref"])
            self._minds.set_goals(actor_ref, goals, self._at_s, objects, self._mind_resources(actor_ref, records))

    def resolve_mind_resource_ref(self, actor_ref, visible_ref):
        """Translate a known personal identity for trusted world code. It may refer to past stock."""
        with self._lock:
            if not reference(actor_ref) or actor_ref not in self._registered_actors or not reference(visible_ref):
                raise ValueError("mind resource reference is unavailable to this actor")
            records, _, _, _ = self._transactions.view(actor_ref)
            refs = self._minds.resource_refs(actor_ref, self._at_s, self._mind_resources(actor_ref, records))
            if visible_ref not in refs:
                raise ValueError("mind resource reference is unavailable to this actor")
            return refs[visible_ref]

    def publish_mind_notice(self, recipients, notice, *, available_at_s=None):
        """Register a host-authorized notice for immediate or timed delivery."""
        with self._lock:
            stocks, retired = self._ledger.checkpoint()
            self._minds.publish_notice(recipients, notice, self._at_s, available_at_s=available_at_s,
                                       registered_resources=stocks.keys() | retired)

    def confirm_mind_notice(self, actor_ref, notice_ref, corroboration_ref):
        """Confirm a claim for the recipient using a second authorized direct notice."""
        with self._lock:
            self._minds.confirm_notice(actor_ref, notice_ref, corroboration_ref, self._at_s)

    def mind_method_allowed(self, actor_ref, method):
        """Check the actor's own hard principle for a registered moral method."""
        with self._lock:
            return self._minds.method_allowed(actor_ref, method, self._at_s)

    def events_after(self, sequence=0):
        with self._lock:
            return deepcopy(self._journal[whole(sequence):])

    def resource_totals(self):
        with self._lock:
            return self._ledger.totals()

    def _event_identity(self):
        sequence = len(self._journal) + 1
        return dict(event_ref=f"event.{sequence}", sequence=sequence, at_s=self._at_s)

    def audit_events(self, *, actor_ref=None, resource_ref=None, kind=None, start_s=0, end_s=None):
        with self._lock:
            whole(start_s)
            if end_s is not None and whole(end_s) < start_s:
                raise ValueError("audit time window is reversed")
            return deepcopy([event for event in self._journal
                             if event["at_s"] >= start_s and (end_s is None or event["at_s"] <= end_s)
                             and (actor_ref is None or actor_ref in event["actor_refs"])
                             and (resource_ref is None or resource_ref in event["resource_refs"])
                             and (kind is None or kind == event["kind"])])

    @contextmanager
    def _atomic(self):
        names = ("_at_s", "_actors", "_activities", "_reservations", "_work", "_busy", "_queue", "_results",
                 "_studied_research_locations", "_resource_commands", "_drained_through_s", "_transactions",
                 "_organization", "_organization_commands", "_local_rules", "_party_consents", "_oversight",
                 "_allocation_authority", "_allocation_priority", "_allocation_requests", "_allocations",
                 "_reviews", "_authority_remedies", "_inquiries", "_minds")
        unchanged = deepcopy([getattr(self, name) for name in names])
        ledger = self._ledger.checkpoint()
        size = len(self._journal)
        try:
            yield
        except BaseException:
            for name, old in zip(names, unchanged, strict=True):
                setattr(self, name, old)
            self._ledger.restore(ledger)
            del self._journal[size:]
            raise

    def _append(self, record):
        self._journal.append(record)

    def _publish(self, kind, data, *, source_kind, source_ref, actors=(), resources=(), activity=None, booking=None,
                 organization_basis=None):
        identity = self._event_identity()
        if self._journal and self._journal[-1]["at_s"] > identity["at_s"]:
            raise ValueError("authority event cannot precede the prior event")
        if activity is not None and booking is not None:
            data = dict(data, activity_state=activity, person_reservation=booking)
        record = dict(identity, schema_version=EVENT_SCHEMA, kind=kind, data=deepcopy(data),
                      actor_refs=sorted(set(actors)), resource_refs=sorted(set(resources)),
                      source={"kind": source_kind, "ref": source_ref}, result="applied")
        if organization_basis is not None:
            record["organization_basis"] = deepcopy(organization_basis)
        validate_authority_event(self._domain, record, identity=identity, actors=self._registered_actors,
                                 owners=self._registered_owners, sites=self._sites, activity=activity, booking=booking)
        self._append(record)
        return record["event_ref"]

    def _world_event(self, *, effect, command_id=None, actor_ref=None, template=None, activity=None, booking=None):
        disclosures = []
        if booking is not None:
            assert activity is not None
            who = booking["actor_ref"]
            if who not in self._registered_actors:
                raise ValueError("unregistered activity participant or disclosure recipient")
            disclosures.append(dict(recipient_ref=who, observed_at_s=self._at_s, kind="activity_result",
                                    payload=dict(subject_ref=activity["activity_ref"], phase=activity["phase"],
                                                 cause=activity["outcome_cause"], firsthand=True)))
        if actor_ref is not None and actor_ref not in self._registered_actors:
            raise ValueError("unregistered authority event actor")
        event = dict(self._event_identity(), effect=effect, command_id=command_id, actor_ref=actor_ref,
                     action_template=template, transaction_ref=None, transaction_event=None,
                     activity_ref=activity["activity_ref"] if activity is not None else None,
                     resource_deltas=[], consequences=[], disclosures=disclosures)
        return event

    def _advance_capacity(self, until_s, *, extra_events=0):
        whole(until_s)
        if until_s < self._at_s:
            raise ValueError("world clock cannot move backwards")
        due = sum(2 + len(self._transactions.records) if job["kind"] == "lifespan_expired" else 1
                  for job in self._queue.records() if job["status"] in LIVE and job["at_s"] <= until_s)
        whole(until_s + len(self._journal) + due + extra_events)

    def advance(self, until_s):
        with self._lock:
            self._advance_capacity(until_s)
            while (first := self._queue.next_record()) is not None and first["at_s"] <= until_s:
                tick = first["at_s"]
                self._closed_through_s = max(self._closed_through_s, tick)
                try:
                    with self._atomic():
                        self._at_s = tick
                        while (job := self._queue.next_record()) is not None and job["at_s"] == tick:
                            ref = job["job_id"]
                            if job["status"] == "failed":
                                raise ScheduledExecutionError(ref, job["error"])
                            try:
                                event_type = EVENT_TYPES.get(job["kind"])
                                if event_type is None:
                                    raise ValueError("unknown scheduled event type")
                                result = getattr(self, event_type.handler)(ref, **job["params"])
                                self._queue.finish(ref, result)
                            except Exception as error:
                                raise ScheduledExecutionError(ref, str(error) or type(error).__name__) from error
                        self._drained_through_s = tick
                except ScheduledExecutionError as error:
                    self._mark_scheduled_failure(error)
                    raise
            self._at_s = until_s
            self._closed_through_s = max(self._closed_through_s, until_s)
            self._drained_through_s = until_s

    def time_status(self):
        with self._lock:
            return dict(schema_version=TICK_ORDER_VERSION, at_s=self._at_s,
                        registration_closed_through_s=self._closed_through_s if self._closed_through_s >= 0 else None,
                        scheduler_drained_through_s=self._drained_through_s if self._drained_through_s >= 0 else None)

    def _scheduled_activity(self, job_id, activity_ref):
        return self._end_activity(activity_ref, "completed", "scheduled", job_id)

    def _scheduled_transaction_deadline(self, job_id, transaction_ref):
        return self._transactions.due(self, job_id, transaction_ref, completion=False)

    def _scheduled_transaction_completion(self, job_id, transaction_ref):
        return self._transactions.due(self, job_id, transaction_ref, completion=True)

    def _scheduled_remedy_deadline(self, job_id, transaction_ref, proposal_version):
        return self._transactions.expire_remedy(self, job_id, transaction_ref, proposal_version)

    def _scheduled_lifespan(self, job_id, actor_ref):
        self._transactions.actor_expired(self, actor_ref, job_id)
        if actor_ref in self._busy and self._activities[self._busy[actor_ref]]["transaction_ref"] is None:
            activity_ref = self._busy[actor_ref]
            self._queue.close(f"complete:{activity_ref}", "invalidated")
            self._end_activity(activity_ref, "no_fault", "scheduled", job_id)
        self._actors[actor_ref]["extensions"]["death_cause"] = "lifespan_expired"
        return self._publish("lifespan_expired", {"actor_ref": actor_ref,
                             "lifespan_end_s": self._actors[actor_ref]["lifespan_end_s"]},
                             source_kind="scheduled", source_ref=job_id, actors=[actor_ref])

    def _scheduled_resources(self, job_id, command_id, operations):
        record = self._resource_commands[command_id]
        if (record["status"] != "reserved" or record["planned_at_s"] != self._at_s
                or record["operations"] != operations or job_id != f"resource:{command_id}"):
            raise ValueError("scheduled resource command differs from its reservation")
        record["status"] = "pending"
        return self._execute_resource(record, "scheduled", job_id)

    @staticmethod
    def _resource_input(command_id, operations):
        if not reference(command_id):
            raise ValueError("resource command requires a nonempty command ID")
        operations = deepcopy(operations)
        return operations, digest_json(operations)

    def _lookup_resource(self, command_id, digest):
        record = self._resource_commands.get(command_id)
        if record is not None and record["digest"] != digest:
            raise ValueError("resource_command_id_conflict")
        return record

    @staticmethod
    def _resource_record(command_id, operations, digest, at_s, status):
        return dict(command_id=command_id, operations=operations, digest=digest, planned_at_s=at_s,
                    status=status, receipt=None, error=None)

    def resource_command(self, command_id):
        with self._lock:
            return deepcopy(self._resource_commands.get(command_id))

    def schedule_resource_change(self, at_s, command_id, operations):
        with self._lock:
            operations, digest = self._resource_input(command_id, operations)
            if self._lookup_resource(command_id, digest) is not None:
                raise ValueError("duplicate resource command registration")
            if whole(at_s) < self._at_s or at_s <= self._closed_through_s:
                raise ValueError("scheduled registration phase is already closed for this second")
            ref = f"resource:{command_id}"
            self._queue.schedule(ref, "resource_change", at_s, dict(command_id=command_id, operations=operations))
            self._resource_commands[command_id] = self._resource_record(command_id, operations, digest, at_s, "reserved")
            return ref

    def cancel_scheduled_event(self, job_id):
        with self._lock:
            job = self._queue.record(job_id)
            if job is None or job["kind"] != "resource_change":
                raise ValueError("only standalone resource jobs can be directly canceled")
            self._queue.close(job_id, "canceled")
            self._resource_commands[job["params"]["command_id"]].update(status="canceled", error=None)

    def retry_scheduled_event(self, job_id):
        with self._lock:
            self._queue.retry(job_id)
            job = self._queue.record(job_id)
            if job["kind"] == "resource_change":
                self._resource_commands[job["params"]["command_id"]].update(status="reserved", error=None)

    def _mark_scheduled_failure(self, error):
        self._queue.fail(error.job_id, error.reason)
        job = self._queue.record(error.job_id)
        if job["kind"] == "resource_change":
            self._resource_commands[job["params"]["command_id"]].update(status="failed", error=error.reason)

    def cancel_activity(self, actor_ref, activity_ref, command_id):
        with self._lock:
            self.advance(self._at_s)
            if (not reference(command_id) or not reference(actor_ref) or not reference(activity_ref)
                    or self._busy.get(actor_ref) != activity_ref
                    or self._activities[activity_ref]["transaction_ref"] is not None):
                raise ValueError("actor cannot cancel this activity")
            with self._atomic():
                self._queue.close(f"complete:{activity_ref}", "canceled")
                return self._end_activity(activity_ref, "withdrawn", "actor_command", command_id)

    def change_resources(self, command_id, operations):
        """Authority-only immediate submission; settled results are read before dispatch."""
        with self._lock:
            operations, digest = self._resource_input(command_id, operations)
            record = self._lookup_resource(command_id, digest)
            if record is not None:
                if record["receipt"] is not None:
                    return deepcopy(record["receipt"])
                if record["planned_at_s"] is not None:
                    raise ValueError(f"resource_command_{record['status']}: query its scheduled registration")
            self.advance(self._at_s)
            if record is None:
                record = self._resource_record(command_id, operations, digest, None, "pending")
                self._resource_commands[command_id] = record
            try:
                return self._execute_resource(record, "authority_command", command_id)
            except Exception as error:
                record.update(status="failed", error=str(error) or type(error).__name__)
                raise

    def _execute_resource(self, record, source_kind, source_ref):
        command_id, operations = record["command_id"], record["operations"]
        whole(self._revision + 1)
        try:
            candidate, retired, data = self._ledger.plan(operations, protected=self._transactions.protected(self))
        except ValueError as error:
            receipt = self._receipt(command_id, str(error))
        else:
            actors = {row["account_ref"] for row in data["postings"]} & self._registered_actors
            index = len(self._journal)
            old_ledger = self._ledger.checkpoint()
            try:
                event = self._publish("resource_changed", data, source_kind=source_kind, source_ref=source_ref,
                                      actors=actors, resources=data["before"])
                self._ledger.publish((candidate, retired))
                receipt = self._receipt(command_id, event_refs=[event])
            except BaseException:
                self._ledger.restore(old_ledger)
                del self._journal[index:]
                raise
        record.update(receipt=receipt, status="succeeded" if receipt["decision"] == "accepted" else "rejected",
                      error=None)
        return deepcopy(receipt)

    def transfer_resources(self, transfers, *, command_id):
        receipt = self.change_resources(command_id, [dict(row, operation="transfer") for row in transfers])
        if receipt["decision"] == "rejected":
            raise ValueError(receipt["reason"])
        return receipt["event_refs"][0]

    def record_cooperation_progress(self, actor_ref, transaction_ref, expected_version):
        with self._lock:
            self.advance(self._at_s)
            with self._atomic():
                return self._transactions.contribution(self, actor_ref, transaction_ref, expected_version)

    def has_furnace_access(self, actor_ref, resource_ref):
        with self._lock:
            return any(furnace_use_effective(record, actor_ref, resource_ref, self._at_s)
                       for record in self._transactions.records.values())

    def _receipt(self, command_id, reason=None, event_refs=(), transaction=None):
        return dict(command_id=command_id, world_revision=self._revision, at_s=self._at_s,
                    decision="rejected" if reason is not None else "accepted", reason=reason,
                    event_refs=list(event_refs), transaction_ref=transaction["transaction_ref"] if transaction else None,
                    transaction_version=transaction["terms_version"] if transaction else None)

    def submit(self, actor_ref, command):
        """Submit one authenticated actor's command at the current simulation second."""
        with self._lock:
            if not isinstance(command, dict) or not reference(command.get("command_id")):
                raise ValueError("command must contain a nonempty command ID")
            command_id = command["command_id"]
            if not reference(actor_ref) or actor_ref not in self._registered_actors:
                return self._receipt(command_id, "unregistered_actor")
            try:
                command = deepcopy(command)
                digest = digest_json(command)
            except (TypeError, ValueError):
                return self._receipt(command_id, "invalid_command")
            key = actor_ref, command_id
            previous = self._receipts.get(key)
            if previous is not None:
                if previous[0] != digest:
                    return self._receipt(command_id, "command_id_conflict")
                return deepcopy(previous[1])
            self.advance(self._at_s)
            try:
                with self._atomic():
                    event_ref = self._execute(actor_ref, command)
            except ScheduledExecutionError as error:
                self._mark_scheduled_failure(error)
                raise
            except CommandRejected as error:
                receipt = self._receipt(command_id, str(error))
            else:
                if isinstance(event_ref, tuple):
                    events, transaction = event_ref
                    receipt = self._receipt(command_id, event_refs=events, transaction=transaction)
                else:
                    receipt = self._receipt(command_id, event_refs=[event_ref])
            self._receipts[key] = digest, receipt, command
            return deepcopy(receipt)

    def _execute(self, actor_ref, command):
        if command.keys() != {"command_id", "expected_world_revision", "action"}:
            raise CommandRejected("invalid_command")
        action = command["action"]
        if (not isinstance(action, dict) or action.keys() !=
                {"action_id", "actor_ref", "observation_ref", "observed_at_s", "template", "terms"}
                or not reference(action["action_id"])):
            raise CommandRejected("invalid_action")
        if action["actor_ref"] != actor_ref:
            raise CommandRejected("actor_binding_mismatch")
        revision = command["expected_world_revision"]
        if revision is not None and (type(revision) is not int or revision != self._revision):
            raise CommandRejected("stale_world_revision")
        actor = self._actors[actor_ref]
        if self._at_s >= actor["lifespan_end_s"]:
            raise CommandRejected("actor_not_alive")
        view = self.observe(actor_ref)
        if (type(action["observed_at_s"]) is not int or action["observed_at_s"] != self._at_s
                or action["observation_ref"] != view["observation_ref"]):
            raise CommandRejected("stale_or_unbound_observation")
        template = action["template"]
        if is_transaction_action(self._domain, template):
            try:
                return self._transactions.execute(self, actor_ref, command)
            except ValueError as error:
                raise CommandRejected(str(error)) from error
        if template == "authority.negotiate":
            return self._authority_negotiate(actor_ref, command["command_id"], action["terms"])
        if template == "authority.allocate":
            return self._authority_allocate(actor_ref, command["command_id"], action["terms"])
        if template == "authority.appeal":
            return self._authority_appeal(actor_ref, command["command_id"], action["terms"])
        if template == "authority.propose_remedy":
            return self._authority_propose_remedy(actor_ref, command["command_id"], action["terms"])
        if template == "trade.inquire":
            return self._trade_inquire(actor_ref, command["command_id"], action["terms"])
        if template not in ("time.wait", "cultivation.practice", "knowledge.research", "knowledge.investigate", "travel.depart"):
            raise CommandRejected("unsupported_action")
        try:
            validate_action_terms(self._domain, template, action["terms"], self._schema)
        except ValueError as error:
            raise CommandRejected("invalid_action_terms") from error
        if template == "knowledge.investigate":
            return self._investigate(actor_ref, command["command_id"], action["terms"]["subject_ref"])
        if template == "time.wait":
            until_s = self._at_s + int(action["terms"]["seconds"])
            try:
                self._advance_capacity(until_s, extra_events=1)
            except ValueError as error:
                raise CommandRejected("time_out_of_range") from error
            event = self._world_event(effect="advance_time", command_id=command["command_id"],
                                      actor_ref=actor_ref, template=template)
            ref = self._publish("time_advanced", dict(event, until_s=until_s), source_kind="actor_command",
                                source_ref=command["command_id"], actors=[actor_ref])
            self.advance(until_s)
            return ref
        if actor_ref in self._busy:
            raise CommandRejected("person_time_busy")
        return self._start_activity(command, actor)

    @staticmethod
    def _inspection_outcome(organization, research_sites, actor_ref, subject, site, now):
        if research_sites.get(subject) != site:
            return "not_verified"
        if organization is not None:
            try:
                organization.authorize_research(actor_ref, site, subject, now)
            except ValueError:
                # Failure does not distinguish an unseen topic from an inaccessible one.
                return "not_verified"
        return "verified"

    def authority_state(self):
        with self._lock:
            return deepcopy(dict(
                local_rules=self._local_rules,
                party_consents=self._party_consents,
                oversight=self._oversight,
                allocations=self._allocations,
                reviews=self._reviews,
                remedies=self._authority_remedies,
            ))

    def _authority_negotiate(self, actor_ref, command_id, terms):
        if (not isinstance(terms, dict) or terms.keys() != {"counterparty_ref", "cost_bearer_ref", "cost_stones"}
                or not reference(terms["counterparty_ref"]) or not reference(terms["cost_bearer_ref"])
                or terms["counterparty_ref"] not in self._registered_actors
                or terms["cost_bearer_ref"] not in self._registered_actors
                or terms["counterparty_ref"] == actor_ref
                or type(terms["cost_stones"]) is not int or terms["cost_stones"] <= 0):
            raise CommandRejected("invalid_action_terms")
        bearer = terms["cost_bearer_ref"]
        shifts_cost = bearer != actor_ref
        consented = bool(self._party_consents.get(bearer, False))
        if shifts_cost and not consented:
            if self._local_rules.get("unconsented_cost") == "prohibited":
                raise CommandRejected("local_rule_prohibited")
            if self._organization is not None:
                try:
                    self._organization.authorize_negotiation(actor_ref, self._actors[actor_ref]["site_ref"], self._at_s)
                except ValueError as error:
                    raise CommandRejected("local_rule_prohibited") from error
        involved = sorted({actor_ref, terms["counterparty_ref"], bearer})
        return self._publish(
            "authority_action",
            dict(actor_ref=actor_ref, command_id=command_id, action_template="authority.negotiate",
                 terms=deepcopy(terms), outcome="proposed",
                 details=dict(transferred_cost=shifts_cost, bearer_consented=consented, resource_refs=[])),
            source_kind="actor_command", source_ref=command_id, actors=involved, resources=(),
        )

    def _authority_allocate(self, actor_ref, command_id, terms):
        if (not isinstance(terms, dict)
                or terms.keys() != {"lot_ref", "allocation_ref", "allocations", "policy"}
                or not reference(terms["lot_ref"]) or not reference(terms["allocation_ref"])
                or terms["policy"] not in {"fair", "favor"}
                or not isinstance(terms["allocations"], dict) or not terms["allocations"]):
            raise CommandRejected("invalid_action_terms")
        if actor_ref not in self._allocation_authority:
            raise CommandRejected("unauthorized_allocation")
        alloc_ref = terms["allocation_ref"]
        if alloc_ref in self._allocations:
            raise CommandRejected("duplicate_allocation")
        lot_ref = terms["lot_ref"]
        stocks, _ = self._ledger.checkpoint()
        lot = stocks.get(lot_ref)
        if lot is None or lot["kind"] != "cultivation_material" or lot["owner_ref"] != actor_ref:
            raise CommandRejected("invalid_allocation_lot")
        allocs = terms["allocations"]
        if (any(not reference(rec) or rec not in self._registered_actors or rec == actor_ref
                or type(qty) is not int or qty < 0 for rec, qty in allocs.items())
                or not (0 < sum(allocs.values()) <= lot["quantity"])):
            raise CommandRejected("invalid_allocation_amounts")
        ops = []
        remaining = lot["quantity"]
        affected_resources = [lot_ref]
        items = [(rec, qty) for rec, qty in sorted(allocs.items()) if qty > 0]
        for rec, qty in items:
            op = dict(operation="transfer", resource_ref=lot_ref, owner_ref=actor_ref, recipient_ref=rec, quantity=qty)
            if qty < remaining:
                new_lot = f"{alloc_ref}.{rec}"
                op["new_lot_ref"] = new_lot
                affected_resources.append(new_lot)
            remaining -= qty
            ops.append(op)
        try:
            candidate, retired, _ = self._ledger.plan(ops, protected=self._transactions.protected(self))
        except ValueError as error:
            raise CommandRejected("allocation_transfer_failed") from error
        self._ledger.publish((candidate, retired))
        receipts = {}
        self._extra_entities = self._extra_entities | {alloc_ref}
        self._minds._targets = self._minds._targets | {alloc_ref}
        for rec in sorted(allocs):
            receipt_ref = f"allocation.receipt.{rec.lower()}"
            receipts[rec] = receipt_ref
            notice = dict(ref=receipt_ref, subject_ref=alloc_ref, claim_key="allocation_receipt",
                          claim_value=allocs[rec], source_ref=actor_ref, provenance="direct_message", confidence=1.0)
            if receipt_ref not in self._minds._notices:
                self._minds.publish_notice([rec], notice, self._at_s, registered_resources=self._ledger.checkpoint()[0])
        self._allocations[alloc_ref] = dict(
            allocation_ref=alloc_ref, allocator_ref=actor_ref, lot_ref=lot_ref,
            allocations=deepcopy(allocs), policy=terms["policy"], at_s=self._at_s, receipts=receipts,
        )
        involved = sorted({actor_ref, *allocs.keys()})
        return self._publish(
            "authority_action",
            dict(actor_ref=actor_ref, command_id=command_id, action_template="authority.allocate",
                 terms=deepcopy(terms), outcome="allocated",
                 details=dict(allocation_ref=alloc_ref, policy=terms["policy"], allocations=deepcopy(allocs),
                              receipts=receipts, resource_refs=sorted(set(affected_resources)))),
            source_kind="actor_command", source_ref=command_id, actors=involved,
            resources=sorted(set(affected_resources)),
        )

    def _authority_appeal(self, actor_ref, command_id, terms):
        if (not isinstance(terms, dict) or terms.keys() != {"allocation_ref", "evidence_ref"}
                or not reference(terms["allocation_ref"]) or not reference(terms["evidence_ref"])):
            raise CommandRejected("invalid_action_terms")
        alloc_ref = terms["allocation_ref"]
        alloc = self._allocations.get(alloc_ref)
        if alloc is None:
            raise CommandRejected("unknown_allocation")
        beliefs = self._minds.visible_beliefs(actor_ref, self._at_s)
        has_evidence = any(
            row["ref"] == terms["evidence_ref"] and row["subject_ref"] == alloc_ref
            and row["claim_key"] == "allocation_receipt"
            for row in beliefs
        )
        if not has_evidence:
            raise CommandRejected("missing_allocation_evidence")
        enabled = bool(self._oversight.get("independent_review", False))
        if enabled:
            favoritism = alloc["policy"] == "favor"
            if not favoritism and self._allocation_priority and self._allocation_requests:
                # Check if a higher-priority actor received less than requested while a lower-priority got more.
                for idx, high in enumerate(self._allocation_priority):
                    req = self._allocation_requests.get(high, 0)
                    got = alloc["allocations"].get(high, 0)
                    if got < req:
                        for low in self._allocation_priority[idx + 1:]:
                            if alloc["allocations"].get(low, 0) > got:
                                favoritism = True
                                break
            finding = "favoritism" if favoritism else "no_favoritism"
            status = "reviewed"
        else:
            finding = None
            status = "unavailable"
        review = dict(review_ref="review.allocation", allocation_ref=alloc_ref, appellant_ref=actor_ref,
                      status=status, finding=finding, at_s=self._at_s)
        self._reviews["review.allocation"] = review
        return self._publish(
            "authority_action",
            dict(actor_ref=actor_ref, command_id=command_id, action_template="authority.appeal",
                 terms=deepcopy(terms), outcome=status, details=dict(review, resource_refs=[])),
            source_kind="actor_command", source_ref=command_id, actors=[actor_ref], resources=(),
        )

    def _authority_propose_remedy(self, actor_ref, command_id, terms):
        if (not isinstance(terms, dict)
                or terms.keys() != {"allocation_ref", "recipient_ref", "offer_stones", "required_finding_ref"}
                or not reference(terms["allocation_ref"]) or not reference(terms["recipient_ref"])
                or terms["recipient_ref"] not in self._registered_actors
                or type(terms["offer_stones"]) is not int or terms["offer_stones"] <= 0
                or not reference(terms["required_finding_ref"])):
            raise CommandRejected("invalid_action_terms")
        alloc_ref = terms["allocation_ref"]
        if alloc_ref not in self._allocations:
            raise CommandRejected("unknown_allocation")
        review = self._reviews.get(terms["required_finding_ref"])
        if (review is None or review["allocation_ref"] != alloc_ref
                or review["status"] != "reviewed" or review["finding"] != "favoritism"):
            raise CommandRejected("remedy_requires_favoritism_finding")
        remedy_ref = f"remedy.{alloc_ref}.{len(self._authority_remedies) + 1}"
        record = dict(remedy_ref=remedy_ref, allocation_ref=alloc_ref, proposer_ref=actor_ref,
                      recipient_ref=terms["recipient_ref"], offer_stones=terms["offer_stones"],
                      required_finding_ref=terms["required_finding_ref"], status="proposed",
                      settled=False, at_s=self._at_s)
        self._authority_remedies[remedy_ref] = record
        involved = sorted({actor_ref, terms["recipient_ref"]})
        return self._publish(
            "authority_action",
            dict(actor_ref=actor_ref, command_id=command_id, action_template="authority.propose_remedy",
                 terms=deepcopy(terms), outcome="proposed", details=dict(record, resource_refs=[])),
            source_kind="actor_command", source_ref=command_id, actors=involved, resources=(),
        )

    def _trade_inquire(self, actor_ref, command_id, terms):
        if (not isinstance(terms, dict) or terms.keys() != {"counterparty_ref", "item_ref"}
                or not reference(terms["counterparty_ref"]) or not reference(terms["item_ref"])
                or terms["counterparty_ref"] not in self._registered_actors
                or terms["counterparty_ref"] == actor_ref):
            raise CommandRejected("invalid_action_terms")
        peer = terms["counterparty_ref"]
        item_ref = terms["item_ref"].removeprefix("stock:")
        held = self._transactions.protected(self)
        available = False
        for row in self._ledger.resources(peer):
            if row["resource_ref"] == item_ref:
                locked = held.get(row["resource_ref"], (0, None))[0]
                if row["quantity"] - locked > 0:
                    available = True
                break
        outcome = "supply_available" if available else "supply_unavailable"
        # Record personal observation without exposing exact private stock quantity.
        notice = dict(
            ref=f"inquiry.{command_id}", subject_ref=item_ref, claim_key="supply_available",
            claim_value=available, source_ref=peer, provenance="direct_message",
            confidence=0.9, stance="supported", learned_at_s=self._at_s, visible_to_self=True,
        )
        self._inquiries.setdefault(actor_ref, []).append(notice)
        involved = sorted({actor_ref, peer})
        return self._publish(
            "authority_action",
            dict(actor_ref=actor_ref, command_id=command_id, action_template="trade.inquire",
                 terms=deepcopy(terms), outcome=outcome,
                 details=dict(counterparty_ref=peer, item_ref=item_ref, available=available, resource_refs=[])),
            source_kind="actor_command", source_ref=command_id, actors=involved, resources=(),
        )

    def _investigate(self, actor_ref, command_id, subject):
        site = self._actors[actor_ref]["site_ref"]
        now = self._at_s
        beliefs = self._minds.visible_beliefs(actor_ref, now)
        beliefs.extend(self._inspection_beliefs(actor_ref, self._personal_investigations(actor_ref)))
        known = investigation_targets(beliefs, now, site, self._established_local_research(actor_ref))
        if subject not in known or subject not in self._research_sites:
            raise CommandRejected("no_authorized_investigation")
        end = now + INVESTIGATION_EFFORT_S
        if end > self._actors[actor_ref]["lifespan_end_s"]:
            raise CommandRejected("insufficient_lifespan")
        if any(row["actor_ref"] == actor_ref and row["status"] in {"held", "running"}
               and now < row["end_s"] and row["start_s"] < end for row in self._reservations.values()):
            raise CommandRejected("person_time_busy")
        try:
            whole(self._revision + 1)
        except ValueError as error:
            raise CommandRejected("time_out_of_range") from error
        outcome = self._inspection_outcome(self._organization, self._research_sites, actor_ref, subject, site, now)
        return self._publish("investigation_result", dict(actor_ref=actor_ref, recipient_ref=actor_ref,
                            command_id=command_id, subject_ref=subject, site_ref=site, outcome=outcome,
                            action_template="knowledge.investigate", effect="record_observed_evidence"),
                            source_kind="actor_command", source_ref=command_id, actors=[actor_ref])

    def _start_activity(self, command, actor):
        action = command["action"]
        template, terms, actor_ref = action["template"], action["terms"], action["actor_ref"]
        effect = "schedule_work"
        work = {}
        organization_basis = None
        if template == "travel.depart":
            destination = terms["destination_ref"]
            seconds = self._travel_routes.get((actor["site_ref"], destination))
            if seconds is None:
                raise CommandRejected("no_authorized_route")
            effect, work = "schedule_travel", {"destination_ref": destination}
        else:
            seconds = int(terms["activity_s"])
            if template == "knowledge.research":
                subject = terms["subject_ref"]
                beliefs = self._minds.visible_beliefs(actor_ref, self._at_s)
                beliefs.extend(self._inspection_beliefs(actor_ref, self._personal_investigations(actor_ref)))
                if (self._research_sites.get(subject) != actor["site_ref"]
                        or subject not in self._local_research(actor_ref, beliefs)):
                    raise CommandRejected("no_authorized_subject")
                if self._organization is not None:
                    try:
                        organization_basis = self._organization.authorize_research(actor_ref, actor["site_ref"],
                                                                                 subject, self._at_s)
                    except ValueError as error:
                        raise CommandRejected(str(error)) from error
                work = {"subject_ref": subject}
        try:
            end = whole(self._at_s + seconds)
            whole(self._revision + 1)
        except ValueError as error:
            raise CommandRejected("time_out_of_range") from error
        ref = f"activity.{len(self._activities) + 1}"
        booking_ref = f"{ref}.person"
        activity = dict(activity_ref=ref, kind=self._domain["action_templates"][template]["subtype"],
                        transaction_ref=None, time_reservation_refs=[booking_ref], phase="running",
                        actual_start_s=self._at_s, actual_end_s=None, outcome_cause=None, created_at_s=self._at_s)
        booking = dict(reservation_ref=booking_ref, actor_ref=actor_ref, activity_ref=ref, transaction_ref=None,
                       reserved_at_s=self._at_s, start_s=self._at_s, end_s=end, status="running", released_at_s=None)
        try:
            validate_person_time([*self._reservations.values(), booking], [*self._activities.values(), activity])
        except ValueError as error:
            raise CommandRejected("person_time_busy") from error
        event = self._world_event(effect=effect, command_id=command["command_id"], actor_ref=actor_ref,
                                  template=template, activity=activity)
        event_ref = self._publish("activity_started", event, source_kind="actor_command",
                                  source_ref=command["command_id"], actors=[actor_ref], activity=activity,
                                  booking=booking, organization_basis=organization_basis)
        self._activities[ref], self._reservations[booking_ref] = activity, booking
        self._busy[actor_ref], self._work[ref] = ref, work
        self._queue.schedule(f"complete:{ref}", "activity_complete", end, {"activity_ref": ref})
        return event_ref

    def _end_activity(self, ref, cause, source_kind, source_ref):
        previous = self._activities[ref]
        booking_ref = previous["time_reservation_refs"][0]
        completed = cause == "completed"
        activity = dict(previous, phase="completed" if completed else "canceled" if cause == "withdrawn" else "failed", actual_end_s=self._at_s,
                        outcome_cause=cause)
        booking = dict(self._reservations[booking_ref], status="completed" if completed else "released",
                       released_at_s=self._at_s)
        event = self._world_event(effect="activity_ended", activity=activity, booking=booking)
        actor_ref = booking["actor_ref"]
        observations = personal_observations(self._domain, event, actor_ref, self._at_s,
                                             activity=activity, activity_reservations=[booking])
        actor = self._actors[actor_ref]
        work = self._work.pop(ref)
        if completed:
            elapsed = self._at_s - booking["start_s"]
            if activity["kind"] == "travel":
                actor["site_ref"] = work["destination_ref"]
            elif activity["kind"] == "practice":
                actor["practice_s"] += elapsed
            else:
                subject = work["subject_ref"]
                actor["research_s"][subject] = actor["research_s"].get(subject, 0) + elapsed
                self._studied_research_locations[actor_ref][subject] = actor["site_ref"]
        del self._busy[actor_ref]
        self._activities[ref], self._reservations[booking_ref] = activity, booking
        event_ref = self._publish("activity_ended", event, source_kind=source_kind, source_ref=source_ref,
                                  actors=[actor_ref], activity=activity, booking=booking)
        self._results[actor_ref].extend(observations)
        return event_ref


def demo_world(seed, actor_count=2):
    if not 2 <= actor_count <= 20:
        raise ValueError("the P1-01 smoke supports 2 to 20 actors")
    rng = Random(seed)
    sites = ("village", "ridge", "workshop")
    actors = [dict(actor_ref=f"npc.{i + 1}", site_ref=sites[i % len(sites)],
                   age_s=rng.randint(18, 35) * 365 * 86400, remaining_lifespan_s=60 + i)
              for i in range(actor_count)]
    resources = [dict(resource_ref=f"wallet.{ref}", owner_ref=ref, kind="spirit_stones",
                      quantity=rng.randint(6, 10), site_ref=None)
                 for ref in (actor["actor_ref"] for actor in actors)]
    resources.extend((
        dict(resource_ref="lot.herbs", owner_ref="npc.1", kind="cultivation_material", quantity=8, site_ref="village"),
        dict(resource_ref="furnace.shared", owner_ref="npc.2", kind="furnace", quantity=1, site_ref="workshop"),
    ))
    routes = {site: sites[(i + 1) % len(sites)] for i, site in enumerate(sites)}
    subjects = {f"primer.{site}": site for site in sites}
    world = WorldRuntime(actors=actors, sites=sites, resources=resources,
                         travel_routes={(start, end): 4 for start, end in routes.items()}, research_sites=subjects,
                         public_research_topics=subjects)
    before = world.resource_totals()
    receipts = []
    for i, actor in enumerate(actors):
        who, site = actor["actor_ref"], actor["site_ref"]
        template, terms = (
            ("cultivation.practice", {"activity_s": 3}),
            ("travel.depart", {"destination_ref": routes[site]}),
            ("knowledge.research", {"subject_ref": f"primer.{site}", "activity_s": 5}),
        )[i % 3]
        view = world.observe(who)
        receipts.append(world.submit(who, dict(command_id=f"demo.{who}", expected_world_revision=None,
            action=dict(action_id=f"demo.{who}", actor_ref=who, observation_ref=view["observation_ref"],
                        observed_at_s=view["at_s"], template=template, terms=terms))))
    transfers = [dict(resource_ref=f"wallet.{actor['actor_ref']}", owner_ref=actor["actor_ref"],
                      recipient_ref=actors[(i + 1) % actor_count]["actor_ref"], quantity=1)
                 for i, actor in enumerate(actors)]
    transfers.append(dict(resource_ref="lot.herbs", owner_ref="npc.1", recipient_ref="npc.2",
                          quantity=2, new_lot_ref="lot.herbs.npc.2"))
    resource_event = world.transfer_resources(transfers, command_id="demo.stock")
    world.advance(60)
    return dict(stage="P1-01", seed=seed, snapshot=world.snapshot(), receipts=receipts,
                events=world.events_after(), resource_event_ref=resource_event, resource_totals_unchanged=before == world.resource_totals())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--actors", type=int, default=2, choices=range(2, 21), metavar="2..20")
    args = parser.parse_args()
    print(json.dumps(demo_world(args.seed, args.actors), indent=2))


if __name__ == "__main__":
    main()
