"""Versioned, data-only P1 checkpoint for trusted host use."""

import errno
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile
from threading import RLock

from .actor_mind import ActorMinds, NOTICE_FIELDS, SCHEMA, _default_profile, _unique, _validate
from .domain import load_domain
from .organization import OrganizationBook, VERSION as ORGANIZATION_VERSION
from .transactions import TransactionBook
from .utility import LOG_VERSION, _contracts
from .versioning import digest_json
from .world_events import EVENT_SCHEMA
from .world_ledger import WorldLedger, reference, whole
from .world_schedule import LIVE, TICK_ORDER_VERSION, EventQueue
from .world_semantics import personal_observations, registered_owners, unique_records
from .world_state import SNAPSHOT_SCHEMA


VERSION = "npc-savegame/1"
TAG = "$save"
_SYNC_PARENT_DIRECTORY = os.name == "posix"
_UNSUPPORTED_DIRECTORY_SYNC = {errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP}
# Services with a lock, derived registries, indexes and journals get reconstructed separately.
STATE_FIELDS = (
    "_at_s", "_sites", "_actors", "_collectives", "_travel_routes", "_research_sites",
    "_public_research_locations", "_studied_research_locations", "_journal", "_organization_commands",
    "_resource_commands", "_closed_through_s", "_drained_through_s", "_activities", "_reservations",
    "_work", "_busy", "_receipts", "_planned_receipts", "_autonomous_runs", "_utility_runs",
    "_utility_history", "_utility_logs", "_planning_rejections", "_initial_mind_sites",
    "_initial_mind_resources", "_local_rules", "_party_consents", "_oversight",
    "_allocation_authority", "_allocation_priority", "_allocation_requests",
    "_extra_entities", "_allocations", "_reviews", "_authority_remedies", "_inquiries",
)
TRANSACTION_FIELDS = ("goals", "records", "disputes", "contributions", "outcomes")
MIND_FIELDS = ("_profiles", "_notices", "_confirmations")


def _ordered_json(value):
    # Map order can affect aliases and replay. Include it in the checksum.
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _checksum(value):
    return sha256(_ordered_json(value).encode("utf-8")).hexdigest()


def _encode(value):
    if isinstance(value, dict):
        if TAG not in value and all(type(key) is str for key in value):
            return {key: _encode(item) for key, item in value.items()}
        return {TAG: "map", "items": [[_encode(key), _encode(item)] for key, item in value.items()]}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, tuple):
        return {TAG: "tuple", "items": [_encode(item) for item in value]}
    if isinstance(value, (set, frozenset)):
        return {TAG: type(value).__name__, "items": sorted(map(_encode, value), key=_ordered_json)}
    if value is None or type(value) in (bool, int, str) or type(value) is float and isfinite(value):
        return value
    raise ValueError("savegame contains an unsupported value")


def _pairs(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError("duplicate savegame key")
        result[key] = val
    return result


def _decode(value):
    if isinstance(value, dict):
        if TAG not in value:
            return {key: _decode(item) for key, item in value.items()}
        if value.keys() != {TAG, "items"} or not isinstance(value["items"], list):
            raise ValueError("invalid savegame container")
        items = value["items"]
        kind = value[TAG]
        if kind == "map":
            if any(not isinstance(pair, list) or len(pair) != 2 for pair in items):
                raise ValueError("invalid savegame mapping")
            return _pairs((_decode(key), _decode(val)) for key, val in items)
        if kind == "tuple":
            return tuple(map(_decode, items))
        if kind in ("set", "frozenset"):
            cls = set if kind == "set" else frozenset
            result = cls(map(_decode, items))
            if len(result) != len(items):
                raise ValueError("duplicate savegame set member")
            return result
        raise ValueError("unknown savegame container")
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


def _versions(domain, schema):
    _, features, _, rules, rules_hash = _contracts()
    return dict(world=SNAPSHOT_SCHEMA, world_contract_sha256=digest_json((domain, schema)),
                mind=SCHEMA["properties"]["schema_version"]["const"], mind_sha256=digest_json(SCHEMA),
                features=features["schema_version"], feature_sha256=digest_json(features),
                events=EVENT_SCHEMA, scheduler=TICK_ORDER_VERSION, score_log=LOG_VERSION,
                organization=ORGANIZATION_VERSION, decision_policy="rules_only", models={"M0": None, "M1": None},
                rules=rules["rule_version"], rules_sha256=rules_hash,
                random_engine="python-random-mt19937")


def _envelope(world):
    world.validate_integrity()
    state = {
        "runtime": {name: getattr(world, name) for name in STATE_FIELDS},
        "ledger": world._ledger.checkpoint(),
        "scheduler": world._queue.records(),
        "transactions": {name: getattr(world._transactions, name) for name in TRANSACTION_FIELDS},
        "minds": {name: getattr(world._minds, name) for name in MIND_FIELDS},
        "organization_catalog": None if world._organization is None else world._organization.catalog,
        "random_state": world._rng.getstate(),
    }
    payload = dict(schema_version=VERSION, versions=_versions(world._domain, world._schema), state=_encode(state))
    return dict(payload=payload, sha256=_checksum(payload))


class SaveDurabilityError(OSError):
    """The new save replaced the old one, but directory durability could not be confirmed."""


def _replace_save(temporary, path):
    if not _SYNC_PARENT_DIRECTORY:
        # Windows keeps the file flush and atomic replace. os.fsync does not
        # provide the equivalent of POSIX parent-directory synchronization.
        os.replace(temporary, path)
        return

    # Open before committing so a directory access failure leaves the old save intact.
    directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.replace(temporary, path)
        try:
            os.fsync(directory)
        except OSError as error:
            if error.errno not in _UNSUPPORTED_DIRECTORY_SYNC:
                raise SaveDurabilityError(
                    error.errno, f"save was replaced but parent directory sync failed: {error.strerror}", path
                ) from error
    finally:
        os.close(directory)


def save_game(world, path):
    """Flush the temporary file, replace the save, then synchronize the POSIX parent when supported."""
    path = Path(path)
    with world._lock:
        data = _ordered_json(_envelope(world)) + "\n"
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                    prefix=f".{path.name}.", suffix=".tmp", delete=False) as output:
                temporary = Path(output.name)
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            _replace_save(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def _require_fields(row, fields):
    if not isinstance(row, dict) or row.keys() != set(fields):
        raise ValueError("unexpected savegame fields")


def _read_payload(path, versions):
    envelope = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_pairs)
    _require_fields(envelope, ("payload", "sha256"))
    payload = envelope["payload"]
    _require_fields(payload, ("schema_version", "versions", "state"))
    if payload["schema_version"] != VERSION or payload["versions"] != versions:
        raise ValueError("savegame version or runtime contracts are incompatible")
    if envelope["sha256"] != _checksum(payload):
        raise ValueError("savegame checksum mismatch")
    return _decode(payload["state"])


def _restore_queue(rows):
    queue = EventQueue()
    if not isinstance(rows, list):
        raise ValueError("invalid saved scheduler")
    queue._records = unique_records(rows, "job_id")
    orders = sorted(whole(job["order"], minimum=1) for job in rows)
    if orders != list(range(1, len(rows) + 1)):
        raise ValueError("saved scheduler sequence has gaps or duplicates")
    queue._next = len(rows)
    for job in rows:
        if job["status"] in LIVE:
            queue._push(job)
    return queue


def _restore_organization(world, catalog):
    book = None if catalog is None else OrganizationBook(
        world._registered_actors, world._registered_owners - world._registered_actors,
        world._sites, world._research_sites, catalog)
    seen = set()
    for event in world._journal:
        if event["kind"] == "organization_changed":
            if book is None:
                raise ValueError("organization history requires a registry")
            detail = event["data"]
            book.apply(detail["operation"], detail["payload"], event["at_s"], event["event_ref"], seen)
        seen.add(event["event_ref"])
    return book


def _restore_results(world):
    results = {actor: [] for actor in world._actors}
    for row in world._journal:
        data = row["data"]
        if row["kind"] == "activity_ended":
            actor = data["person_reservation"]["actor_ref"]
            results[actor].extend(personal_observations(world._domain, data, actor, world._at_s,
                activity=data["activity_state"], activity_reservations=[data["person_reservation"]]))
        elif row["kind"] == "transaction_transition":
            tx = data["transaction"]
            context = dict(transaction=tx, activity=data["activity"], activity_reservations=data["bookings"])
            transition = data["event"]["transaction_event"]["event"]
            if transition in world._domain["transaction_protocol"]["ledger_posting"]["transition_effects"]:
                context.update(resources_before=data["resources_before"], resources_after=data["resources_after"],
                               ownership={"actor_refs": list(world._actors), "collective_owners": world._collectives})
            for actor in tx["roles"].values():
                results[actor].extend(personal_observations(world._domain, data["event"], actor, world._at_s, **context))
    return results


def _restore_minds(world, state, resource_refs):
    _require_fields(state, MIND_FIELDS)
    actors = world._registered_actors
    sources = world._registered_owners | set(world._sites) | world._research_sites.keys()
    book = ActorMinds(actors, {}, sources, sources | world._transactions.goals.keys() | world._extra_entities,
                      initial_objects={}, initial_resources={}, registered_resources=())
    for ref, (recipients, notice, resource) in state["_notices"].items():
        if type(resource) is not bool:
            raise ValueError("invalid saved mind notice classification")
        # Classify the subject as it was known at publication, even if stock later reused a site name.
        book.publish_notice(sorted(recipients), {field: notice[field] for field in NOTICE_FIELDS}, 0,
                            available_at_s=notice["learned_at_s"],
                            registered_resources=resource_refs if resource else ())
        if book._notices.get(ref) != (recipients, notice, resource):
            raise ValueError("saved mind notice differs from authorized registration")
    for (actor, ref), confirmed in state["_confirmations"].items():
        claim = book._require_notice(actor, ref, world._at_s)
        if not isinstance(confirmed, set) or claim["source_ref"] not in confirmed or len(confirmed) < 2:
            raise ValueError("invalid mind confirmation sources")
        # Reuse the normal matching and disclosure checks for every corroborating source.
        for other in confirmed - {claim["source_ref"]}:
            for corroboration, _ in book._visible_notices(actor, world._at_s):
                if corroboration["source_ref"] == other:
                    try:
                        book.confirm_notice(actor, ref, corroboration["ref"], world._at_s)
                    except ValueError:
                        continue
                    break
            else:
                raise ValueError("saved confirmation lacks authorized corroboration")
    for actor, profile in state["_profiles"].items():
        book._require_actor(actor)
        _require_fields(profile, _default_profile())
        for field, value in profile.items():
            _validate(field, value)
        _unique(profile["goals"], "ref")
        _unique(profile["relationships"], "peer_ref")
        _unique(profile["morality"]["principles"], "method")
        for row in profile["relationships"]:
            if row["peer_ref"] not in actors - {actor} or row["updated_at_s"] != 0:
                raise ValueError("invalid saved relationship seed")
        for row in profile["goals"]:
            for ref in row["precondition_refs"]:
                book._require_notice(actor, ref, world._at_s)
        for row in profile["morality"]["principles"]:
            for ref in row["exception_evidence_refs"]:
                book._require_notice(actor, ref, 0)
        book._profiles[actor] = profile
    return book


def _validate_receipt(world, journal, receipt, command_id, actor=None, *, direct=False):
    if (receipt["command_id"] != command_id or whole(receipt["at_s"]) > world._at_s
            or whole(receipt["world_revision"]) > world._revision):
        raise ValueError("saved receipt does not match its command or world time")
    refs = receipt["event_refs"]
    if not isinstance(refs, list) or receipt["decision"] not in ("accepted", "rejected"):
        raise ValueError("invalid saved command outcome")
    if receipt["decision"] == "rejected":
        if refs or not reference(receipt["reason"]):
            raise ValueError("rejected receipt has invalid results")
        return
    if not refs or len(set(refs)) != len(refs) or receipt["reason"] is not None:
        raise ValueError("accepted receipt is missing its events")
    ending = journal[refs[-1]]
    payment = None
    if ending["kind"] == "transaction_note" and ending["data"]["operation"] == "remedy_accepted":
        payment = ending["data"]["details"]["payment_event_ref"]
    for ref in refs:
        event = journal[ref]
        if ((actor is not None and actor not in event["actor_refs"]) or event["at_s"] > receipt["at_s"]
                or event["sequence"] + event["at_s"] > receipt["world_revision"]):
            raise ValueError(f"saved receipt references unrelated event {ref}")
        if direct and ref != payment and event["source"] != {"kind": "actor_command", "ref": command_id}:
            raise ValueError(f"saved command source does not match {ref}")
    if direct and payment is not None and refs != [payment, ending["event_ref"]]:
        raise ValueError("saved compensation receipt lacks its attached payment")


def _validate_runtime_indexes(world):
    journal = {row["event_ref"]: row for row in world._journal}
    actors = world._registered_actors
    schedule = world._queue.records()
    closed = whole(world._closed_through_s, minimum=-1)
    drained = whole(world._drained_through_s, minimum=-1)
    if not drained <= world._at_s <= max(0, closed) or closed < drained:
        raise ValueError("invalid saved scheduler phase")
    if any(row["status"] in LIVE and row["at_s"] <= drained for row in schedule):
        raise ValueError("live work appears in a drained scheduler phase")
    if (world._initial_mind_sites.keys() != actors or world._initial_mind_resources.keys() != actors
            or world._studied_research_locations.keys() != actors
            or any(site not in world._sites for site in world._initial_mind_sites.values())
            or any(world._research_sites.get(ref) != site
                   for ref, site in world._public_research_locations.items())):
        raise ValueError("invalid saved personal knowledge indexes")
    for actor, rows in world._studied_research_locations.items():
        if rows.keys() != world._actors[actor]["research_s"].keys() or any(
                world._research_sites.get(ref) != site for ref, site in rows.items()):
            raise ValueError("saved study records conflict with completed research")
    for name in ("_planning_rejections", "_utility_history"):
        if not getattr(world, name).keys() <= actors:
            raise ValueError("unregistered actor in saved planning cache")
    for actor, key in (world._receipts.keys() | world._planned_receipts.keys() | world._autonomous_runs.keys()
                       | world._utility_runs.keys() | world._utility_logs.keys()):
        if actor not in actors or not reference(key):
            raise ValueError("unregistered actor or command in saved receipt index")
    direct_events = set()
    for (actor, key), (digest, receipt, request) in world._receipts.items():
        if request["command_id"] != key or digest_json(request) != digest:
            raise ValueError("saved command digest or identifier mismatch")
        _validate_receipt(world, journal, receipt, key, actor, direct=True)
        direct_events.update(receipt["event_refs"])
    for (actor, key), ((observation, choice), receipt) in world._planned_receipts.items():
        if not reference(observation) or not reference(choice):
            raise ValueError("invalid saved candidate binding")
        direct = world._receipts.get((actor, key))
        if direct is not None and direct[1] != receipt:
            raise ValueError("saved candidate receipt differs from command receipt")
        _validate_receipt(world, journal, receipt, key, actor)
    for key, (signature, receipt) in world._organization_commands.items():
        _validate_receipt(world, journal, receipt, key)
        detail = journal[receipt["event_refs"][0]]["data"]
        if detail["command_id"] != key or digest_json((detail["operation"], detail["payload"])) != signature:
            raise ValueError("saved organization command conflicts with history")
    for ref, event in journal.items():
        kind, source = event["kind"], event["source"]
        if source["kind"] == "actor_command" and kind not in {"activity_ended"}:
            if kind == "transaction_note" and event["data"]["operation"] == "contribution":
                continue
            if ref not in direct_events:
                raise ValueError(f"saved history is missing the command receipt for {ref}")
        if kind == "resource_changed" and source["kind"] == "authority_command" and ref not in direct_events:
            record = world._resource_commands.get(source["ref"])
            if record is None or record["receipt"] is None or record["receipt"]["event_refs"] != [ref]:
                raise ValueError(f"saved history is missing the resource receipt for {ref}")
        if kind == "organization_changed":
            receipt = world._organization_commands.get(source["ref"])
            if receipt is None or receipt[1]["event_refs"] != [ref]:
                raise ValueError(f"saved history is missing the organization receipt for {ref}")

    for cache in (world._autonomous_runs, {key: result for key, (_, result) in world._utility_runs.items()}):
        for key, result in cache.items():
            planned = world._planned_receipts.get(key)
            if result["receipt"] != (None if planned is None else planned[1]):
                raise ValueError("saved autonomous decision conflicts with its planned receipt")
            if (result["candidate"] is None) != (planned is None) or (
                    planned is not None and result["candidate"]["candidate_id"] != planned[0][1]):
                raise ValueError("saved autonomous candidate differs from its submission")
    if not world._utility_runs.keys() <= world._utility_logs.keys():
        raise ValueError("saved utility decision has no audit log")
    for (actor, key), audit in world._utility_logs.items():
        if audit["actor_ref"] != actor or audit["decision_id"] != key:
            raise ValueError("saved utility audit is indexed under another decision")
        run = world._utility_runs.get((actor, key))
        if run is None:
            if audit["execution"] is None or audit["execution"]["decision"] != "error":
                raise ValueError("saved unfinished utility decision lacks its failure")
            continue
        mode, result = run
        candidate, receipt = result["candidate"], result["receipt"]
        if (audit["schema_version"] != LOG_VERSION or audit["score_mode"] != mode
                or audit["selected_candidate_id"] != (None if candidate is None else candidate["candidate_id"])
                or audit["execution"] != (None if receipt is None else
                    {field: receipt[field] for field in ("command_id", "at_s", "decision", "reason")})):
            raise ValueError("saved utility decision disagrees with its audit")


def load_game(cls, path):
    """Return a new runtime after the entire checkpoint has passed validation."""
    domain, schema = load_domain()
    try:
        state = _read_payload(path, _versions(domain, schema))
        _require_fields(state, ("runtime", "ledger", "scheduler", "transactions", "minds",
                                "organization_catalog", "random_state"))
        _require_fields(state["runtime"], STATE_FIELDS)
        _require_fields(state["transactions"], TRANSACTION_FIELDS)
        world = cls.__new__(cls)
        world._domain, world._schema, world._lock = domain, schema, RLock()
        for name in STATE_FIELDS:
            setattr(world, name, state["runtime"][name])
        actors, owners = registered_owners(domain["resource_ownership"], {
            "actor_refs": list(world._actors), "collective_owners": world._collectives,
        })
        world._registered_actors, world._registered_owners = frozenset(actors), frozenset(owners)
        stocks, retired = state["ledger"]
        world._ledger = WorldLedger(stocks.values(), owners, world._sites, domain["resources"])
        if stocks != world._ledger.checkpoint()[0] or not isinstance(retired, set) or (
                retired & stocks.keys() or not all(map(reference, retired))):
            raise ValueError("invalid saved ledger identity or retirement index")
        world._ledger.restore((stocks, retired))
        world._queue = _restore_queue(state["scheduler"])
        world._transactions = TransactionBook(state["transactions"]["goals"])
        for name in TRANSACTION_FIELDS[1:]:
            setattr(world._transactions, name, state["transactions"][name])
        world._organization = _restore_organization(world, state["organization_catalog"])
        world._rng = Random()
        world._rng.setstate(state["random_state"])
        world.validate_integrity()
        _validate_runtime_indexes(world)
        world._results = _restore_results(world)
        world._minds = _restore_minds(world, state["minds"], stocks.keys() | retired)
        return world
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError, ValueError) as error:
        raise ValueError(f"invalid savegame: {error}") from error
